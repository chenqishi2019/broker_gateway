"""Read-only Tiger OpenAPI adapter for one explicitly configured paper account."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import tempfile
from importlib.metadata import version
from pathlib import Path

from ..config import account_reference, decimal_value, read_private, utc_now
from ..errors import AuthenticationRequired, BrokerRejected, GatewayError
from .futu import stock_id

_SDK_VERSION = "3.9.5"


def _checked_response(method: str, response: dict) -> dict:
    if not isinstance(response, dict) or type(response.get("code")) is not int or response["code"] != 0:
        raise GatewayError("Tiger query failed")
    data = response.get("data")
    if isinstance(data, str):  # Also supported by TigerResponse.parse_response_content.
        data = json.loads(data)
    if not isinstance(data, dict):
        raise GatewayError("missing Tiger response data")
    if any(obj.get("nextPageToken") not in (None, "") for obj in (response, data)):
        raise GatewayError("incomplete Tiger response: additional page available")
    if method in ("accounts", "positions", "active_orders"):
        items = data.get("items")
        if not isinstance(items, list) or not all(isinstance(row, dict) for row in items):
            raise GatewayError("missing or malformed Tiger response items")
    return dict(response, data=data)


def _client(credentials: dict, directory: Path):
    # The SDK automatically loads environment keys and searches the current
    # directory for account, token and server overrides. Never inherit these.
    if any(key.startswith("TIGEROPEN_") for key in os.environ):
        raise GatewayError("Tiger requires an isolated environment without TIGEROPEN_* overrides")
    try:
        if version("tigeropen") != _SDK_VERSION:
            raise GatewayError(f"Tiger requires tigeropen=={_SDK_VERSION}")
        from tigeropen import __VERSION__
        if __VERSION__ != _SDK_VERSION:
            raise GatewayError("unexpected Tiger SDK version")
        from tigeropen.tiger_open_config import TigerOpenClientConfig
        from tigeropen.trade.trade_client import TradeClient
    except ImportError:
        raise GatewayError("install the tiger optional dependency") from None

    class _PaperTradeClient(TradeClient):
        # The pinned SDK calls this private hook before converting missing
        # data.items to [] and dropping nextPageToken from get_open_orders.
        def _TradeClient__fetch_data(self, request):
            if (request._method not in ("accounts", "prime_assets", "positions", "active_orders")
                    or request.biz_model.account != self._account):
                raise GatewayError("unexpected Tiger read request")
            return _checked_response(request._method, super()._TradeClient__fetch_data(request))

    logger = logging.Logger("gateway.tiger")
    logger.disabled = True
    logger.propagate = False
    with tempfile.TemporaryDirectory() as empty:
        config = TigerOpenClientConfig(enable_dynamic_domain=False, props_path=empty)
        config.account = credentials["paper_account"]
        if credentials.get("auth") == "oauth2":
            from tigeropen.auth.oauth2 import OAuth2Authentication
            from ..tiger_oauth import authentication

            config.authentication = authentication(directory)
            if not isinstance(config.authentication, OAuth2Authentication):
                raise AuthenticationRequired("Tiger requires read-only OAuth authorization")
        else:
            config.tiger_id = credentials["tiger_id"]
            config.private_key = credentials["private_key"]
            config.token = credentials.get("token")
        config.token_refresh_duration = 0
        config.retry_max_tries = 0
        if not config.is_paper or config.server_url != "https://openapi.tigerfintech.com/gateway":
            raise GatewayError("unsupported Tiger client configuration")
        return _PaperTradeClient(config, logger=logger)


def _symbol(row, account: str) -> str:
    contract = row.contract
    if (str(row.account) != account or contract.market != "CN"
            or contract.sec_type != "STK" or contract.currency != "CNH"
            or not re.fullmatch(r"(?:00|30|60|68)[0-9]{4}", contract.symbol)):
        raise GatewayError("unexpected Tiger account or equity contract")
    return contract.symbol


def _shares(value) -> int:
    count = decimal_value(value)
    if count < 0 or count != count.to_integral_value():
        raise GatewayError("invalid Tiger equity quantity")
    return int(count)


def _holdings(client, account: str) -> tuple:
    assets = client.get_prime_assets(account=account)
    # The securities segment's buying power can include financing. Only use
    # cash held in CNH and its separately reported tradable amount.
    funds = assets.segments["S"].currency_assets["CNH"]
    balance = decimal_value(funds.cash_balance)
    available = decimal_value(funds.cash_available_for_trade)
    if (str(assets.account) != account or funds.currency != "CNH"
            or not 0 <= available <= balance):
        raise GatewayError("invalid Tiger CNH balance")
    positions = {}
    for row in client.get_positions(account=account, market="CN", sec_type="STK", currency="CNH"):
        symbol = _symbol(row, account)
        quantity = _shares(row.position_qty)
        salable = _shares(row.salable_qty)
        if symbol in positions or salable > quantity:
            raise GatewayError("inconsistent Tiger position")
        positions[symbol] = {
            "stock_id": stock_id(symbol, "CN"), "symbol": symbol,
            "qty": str(quantity), "available_qty": str(salable),
            "avg_cost": str(decimal_value(row.average_cost)),
            "market_value": str(decimal_value(row.market_value)),
        }
    return balance, available, positions


def _orders(client, account: str) -> list[dict]:
    orders = {}
    for row in client.get_open_orders(account=account, market="CN", sec_type="STK"):
        symbol = _symbol(row, account)
        order_id = str(row.id)
        if (order_id in orders or not re.fullmatch(r"[1-9][0-9]*", order_id)
                or row.order_type != "LMT" or row.action not in ("BUY", "SELL")
                or row.quantity_scale or row.filled_scale):
            raise GatewayError("unsupported Tiger working order")
        qty, filled = _shares(row.quantity), _shares(row.filled)
        state = row.status.name
        if (state not in ("PENDING_NEW", "NEW", "HELD", "PARTIALLY_FILLED", "PENDING_CANCEL")
                or filled >= qty or (state == "PARTIALLY_FILLED" and not filled)
                or (filled and state not in ("PARTIALLY_FILLED", "PENDING_CANCEL"))):
            raise GatewayError("inconsistent Tiger working order")
        orders[order_id] = {
            "order_id": order_id, "symbol": symbol, "side": 1 if row.action == "BUY" else 2,
            "qty": str(qty), "cum_qty": str(filled), "price": str(decimal_value(row.limit_price, True)),
            "avg_fill_price": str(decimal_value(row.avg_fill_price, True)) if filled else "0",
            "status": 3 if filled else 2,
        }
    return list(orders.values())


class TigerBroker:
    name = "tiger"

    def __init__(self, settings):
        self.path = settings.directory / "tiger.json"

    def _read(self, operation: str, policy: dict | None = None, history_since: str | None = None):
        if history_since is not None:
            raise GatewayError("Tiger read-only sync cannot reconcile historical orders")
        try:
            credentials = read_private(self.path)
            account = credentials.get("paper_account")
            oauth = credentials.keys() == {"paper_account", "auth"} and credentials["auth"] == "oauth2"
            signed = credentials.keys() - {"token"} == {"paper_account", "tiger_id", "private_key"}
            if (not isinstance(account, str) or not re.fullmatch(r"[0-9]{17}", account)
                    or not (oauth or signed)
                    or any(not isinstance(v, str) or not v.strip() for v in credentials.values())):
                raise AuthenticationRequired("configure Tiger paper credentials in private tiger.json")

            identity = {"account_ref": account_reference(self.name, account),
                        "broker_account_id": account, "broker": self.name,
                        "environment": "SIMULATE", "market": "CN"}
            if operation != "accounts" and (
                    not policy or any(policy.get(k) != v for k, v in identity.items())
                    or policy.get("execution_enabled") or policy.get("allowed_run_id")):
                raise AuthenticationRequired("Tiger requires a matching read-only paper policy")

            client = _client(credentials, self.path.parent)
            profiles = client.get_managed_accounts(account=account)
            matches = [row for row in profiles if str(row.account) == account]
            if len(matches) != 1 or matches[0].account_type != "PAPER" or (oauth and len(profiles) != 1):
                raise AuthenticationRequired("Tiger did not confirm the selected PAPER account")
            if operation == "accounts":
                return [dict(identity, name="老虎证券 · 沪深模拟（只读）")]
            if operation == "orders":
                return _orders(client, account)

            balance, cash, positions = _holdings(client, account)
            orders = _orders(client, account)
            check_balance, check_cash, current = _holdings(client, account)
            # Moving market values alone do not invalidate a snapshot.
            if ((balance, cash) != (check_balance, check_cash) or positions.keys() != current.keys()
                    or any(positions[s][k] != current[s][k] for s in positions
                           for k in ("qty", "available_qty", "avg_cost"))):
                raise GatewayError("Tiger holdings changed during sync")
            return dict(identity, cash=str(cash), cash_balance=str(balance),
                        frozen_cash=str(balance - cash), positions=list(current.values()),
                        orders=orders, as_of=utc_now(), cumulative_fills_only=True)
        except GatewayError:
            raise
        except Exception:
            # The SDK may include the request headers and body in exceptions.
            raise GatewayError("Tiger read failed. Check local credentials, connection and account data") from None

    async def list_accounts(self) -> list[dict]:
        return await asyncio.to_thread(self._read, "accounts")

    async def snapshot(self, policy: dict, history_since: str | None = None) -> dict:
        return await asyncio.to_thread(self._read, "snapshot", policy, history_since)

    async def list_orders(self, policy: dict, history_since: str | None = None) -> list[dict]:
        return await asyncio.to_thread(self._read, "orders", policy, history_since)

    async def place_order(self, policy: dict, payload: dict, command_id: str, before_submit=None) -> dict:
        raise BrokerRejected("Tiger integration is read-only")

    async def cancel_order(self, policy: dict, order_id: str, before_submit=None) -> dict:
        raise BrokerRejected("Tiger integration is read-only")

    async def close(self) -> None:
        return
