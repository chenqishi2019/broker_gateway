"""Read-only MyQuant paper stock accounts. See docs/Gmtrade.md."""
from __future__ import annotations

import asyncio
import json
import os
import platform
import re
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

from ..config import account_reference, decimal_value, parse_time, utc_now
from ..errors import AuthenticationRequired, BrokerRejected, GatewayError

_ENDPOINT = "api.myquant.cn:9000"
_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _rows(account_id, request, query, response):
    # gmtrade 3.0.6 get_orders/get_positions collapse both errors and empty
    # results to []. Retain the status at the underlying SDK boundary instead.
    status, data = query(request(account_id=account_id).SerializeToString())
    if status != 0 or not isinstance(data, bytes):
        raise GatewayError("gmtrade query failed")
    rows = response.FromString(data).data
    if any(row.account_id != account_id for row in rows):
        raise AuthenticationRequired("gmtrade account mismatch")
    return rows


def _symbol(value):
    if not re.fullmatch(r"(?:SHSE\.(?:60|68)|SZSE\.(?:00|30))[0-9]{4}", value):
        raise GatewayError("unsupported gmtrade security")
    exchange, code = value.split(".")
    if exchange == "SHSE":
        return "SH." + code, code + ".XSHG"
    return "SZ." + code, code + ".XSHE"


def _positions(rows):
    positions = {}
    for row in rows:
        symbol, security = _symbol(row.symbol)
        qty, today, frozen = row.volume, row.volume_today, row.order_frozen
        if (row.side != 1 or symbol in positions or min(today, frozen, row.available) < 0
                or today + frozen > qty or row.available > qty):
            raise GatewayError("invalid gmtrade stock position")
        if not qty:
            continue
        positions[symbol] = {
            "stock_id": security, "symbol": symbol, "qty": str(qty),
            "available_qty": str(min(row.available, qty - today - frozen)),
            "avg_cost": str(decimal_value(row.vwap)),
            "market_value": str(decimal_value(row.price) * qty),
        }
    return positions


def _orders(rows):
    orders = {}
    for row in rows:
        symbol, _ = _symbol(row.symbol)
        key, qty, filled = row.cl_ord_id, row.volume, row.filled_volume
        # SDK enum -> protocol v1. A pending cancellation still reserves stock/cash.
        status = {10: 1, 1: 2, 2: 3, 3: 4, 5: 7 if filled else 5,
                  6: 3 if filled else 2, 8: 6, 12: 7 if filled else 5}.get(row.status)
        if (not status or not key.strip() or key in orders or row.side not in (1, 2)
                or row.order_type != 1 or qty <= 0 or not 0 <= filled <= qty
                or (status in (1, 2, 5, 6) and filled)
                or (status in (3, 7) and not 0 < filled < qty)
                or (status == 4 and filled != qty)):
            raise GatewayError("unsupported or inconsistent gmtrade order")
        orders[key] = {
            "order_id": key, "symbol": symbol, "side": row.side, "status": status,
            "qty": str(qty), "price": str(decimal_value(row.price, True)),
            "cum_qty": str(filled), "avg_fill_price": str(decimal_value(row.filled_vwap, True)) if filled else "0",
        }
    return list(orders.values())


def _funds(rows):
    if len(rows) != 1:
        raise GatewayError("expected exactly one gmtrade cash record")
    row = rows[0]
    cash, frozen = decimal_value(row.available), decimal_value(row.order_frozen)
    if min(cash, frozen) < 0:
        raise GatewayError("invalid gmtrade stock balance")
    return {"cash": str(cash), "frozen_cash": str(frozen), "cash_balance": str(cash + frozen),
            "total_assets": str(decimal_value(row.nav))}


def _query(trade, account_id, token):
    trade.gmtradelogger.disabled = True
    trade.set_endpoint(_ENDPOINT)
    trade.set_token(token)
    # Public login discards the native result and stores a global default account.
    if trade.py_gmi_login(account_id) != 0:
        raise AuthenticationRequired("gmtrade simulation login failed")
    cash = (account_id, trade.GetCashReq, trade.py_gmi_get_cash, trade.Cashes)
    holdings = (account_id, trade.GetPositionsReq, trade.py_gmi_get_positions, trade.Positions)
    funds = _funds(_rows(*cash))
    positions = _positions(_rows(*holdings))
    orders = _orders(_rows(account_id, trade.GetOrdersReq, trade.py_gmi_get_orders, trade.Orders))
    check = _funds(_rows(*cash))
    latest = _positions(_rows(*holdings))
    if (any(funds[k] != check[k] for k in ("cash", "frozen_cash"))
            or positions.keys() != latest.keys()
            or any(p[k] != latest[s][k] for s, p in positions.items() for k in ("qty", "available_qty", "avg_cost"))):
        raise GatewayError("gmtrade account changed during synchronization")
    return dict(check, positions=list(latest.values()), orders=orders, as_of=utc_now(), cumulative_fills_only=True)


def _worker():
    # Native SDK state is process-global. Keep native logging and initialization
    # failures (including sys.exit) out of the gateway and its event stream.
    with os.fdopen(os.dup(1), "w") as reply:
        os.dup2(2, 1)
        try:
            from importlib.metadata import version

            if version("gmtrade") != "3.0.6":
                return 3
            from gmtrade.api import trade

            account_id, token = json.load(sys.stdin)
            result = _query(trade, account_id, token)
            json.dump(result, reply, allow_nan=False)
        except AuthenticationRequired:
            return 4
        except (ImportError, OSError, SystemExit):
            return 3
        except Exception:
            return 1
    return 0


class GmtradeBroker:
    name = "gmtrade"

    def __init__(self, settings):
        self._token = os.environ.get("GMTRADE_SIM_TOKEN", "")
        account_id = os.environ.get("GMTRADE_SIM_ACCOUNT_ID", "")
        self.account = {"account_ref": account_reference(self.name, account_id),
                        "broker_account_id": account_id, "broker": self.name,
                        "environment": "SIMULATE", "market": "CN"}

    async def _read(self):
        account_id = self.account["broker_account_id"]
        if (not self._token.strip() or not account_id or re.search(r"[,\s]", account_id)
                or self._token == account_id):
            raise AuthenticationRequired("请在本机设置 GMTRADE_SIM_TOKEN 和单个 GMTRADE_SIM_ACCOUNT_ID")
        if (sys.platform != "linux" or platform.machine() != "x86_64"
                or sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 10)):
            raise GatewayError("掘金仿真网关需要 Linux x86_64 和 CPython 3.10")
        with tempfile.TemporaryDirectory() as directory:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-I", "-m", __name__, env={}, cwd=directory, stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                request = json.dumps([account_id, self._token]).encode()
                output, _ = await asyncio.wait_for(process.communicate(request), timeout=20)
            except asyncio.TimeoutError:
                raise GatewayError("掘金仿真查询超时") from None
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
        if process.returncode == 3:
            raise GatewayError("请在网关虚拟环境安装并检查 gmtrade==3.0.6")
        if process.returncode == 4:
            raise AuthenticationRequired("掘金仿真登录失败或账户不匹配")
        if process.returncode:
            raise GatewayError("掘金仿真查询失败或账户数据不一致")
        return json.loads(output)

    async def list_accounts(self) -> list[dict]:
        await self._read()
        return [dict(self.account, name="掘金线上仿真（只读）")]

    async def snapshot(self, policy: dict, history_since: str | None = None) -> dict:
        if (any(policy.get(k) != value for k, value in self.account.items())
                or policy.get("execution_enabled") or policy.get("allowed_run_id")):
            raise AuthenticationRequired("仅可同步本机指定的掘金只读仿真账户")
        day = datetime.now(_SHANGHAI).date()
        if history_since is not None and parse_time(history_since).astimezone(_SHANGHAI).date() != day:
            raise GatewayError("掘金仿真仅提供日内委托，无法跨日对账")
        data = await self._read()
        if datetime.now(_SHANGHAI).date() != day:
            raise GatewayError("掘金仿真查询跨日，请重新同步")
        return dict(self.account, **data)

    async def list_orders(self, policy: dict, history_since: str | None = None) -> list[dict]:
        return (await self.snapshot(policy, history_since))["orders"]

    async def place_order(self, policy: dict, payload: dict, command_id: str, before_submit=None) -> dict:
        raise BrokerRejected("掘金仿真仅支持只读同步")

    async def cancel_order(self, policy: dict, order_id: str, before_submit=None) -> dict:
        raise BrokerRejected("掘金仿真仅支持只读同步")

    async def close(self) -> None:
        self._token = ""


if __name__ == "__main__":
    sys.exit(_worker())
