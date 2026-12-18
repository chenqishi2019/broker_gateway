"""Separate read-only and locally authorized Tiger PAPER profiles."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import tempfile
from importlib.metadata import version
from pathlib import Path

import httpx

from ..config import account_reference, decimal_value, read_private, utc_now
from ..errors import AuthenticationRequired, BrokerRejected, GatewayError, UnknownOrder
from .futu import stock_id
from .tiger_orders import check_order_page, paper_orders
from .tiger_submit import Submission, submit_cancel, submit_limit

_SDK_VERSION = "3.9.5"


def _checked_response(method: str, response: dict, trading: bool = False) -> dict:
    if (trading and method in ("place_order", "cancel_order") and isinstance(response, dict)
            and type(response.get("code")) is int and response["code"] in (1000, 1010, 4000)
            and response.get("data") in (None, "", {})):
        raise BrokerRejected("Tiger rejected parameters or permission")
    if not isinstance(response, dict) or type(response.get("code")) is not int or response["code"] != 0:
        raise GatewayError("Tiger query failed")
    data = response.get("data")
    if isinstance(data, str):  # Also supported by TigerResponse.parse_response_content.
        data = json.loads(data)
    if not isinstance(data, dict):
        raise GatewayError("missing Tiger response data")
    if (response.get("nextPageToken") not in (None, "") or
            (data.get("nextPageToken") not in (None, "") and not (trading and method == "orders"))):
        raise GatewayError("incomplete Tiger response: additional page available")
    if trading and method in ("active_orders", "orders"):
        check_order_page(method, data)
    if method in ("accounts", "positions", "active_orders"):
        items = data.get("items")
        if not isinstance(items, list) or not all(isinstance(row, dict) for row in items):
            raise GatewayError("missing or malformed Tiger response items")
        if trading and method == "positions":
            for row in items:
                qty = _shares(row.get("positionQty", row.get("position")))
                if (row.get("positionScale") not in (None, 0) or _shares(row.get("salableQty")) > qty
                        or ("position" in row and _shares(row["position"]) != qty)
                        or decimal_value(row.get("marketValue"), bool(qty)) < 0):
                    raise GatewayError("inconsistent Tiger PAPER position")
    return dict(response, data=data)


def _client(credentials: dict, directory: Path, submission: Submission | None = None):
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

    trading = credentials.get("auth") == "oauth2_paper"
    allowed = {"accounts", "prime_assets", "positions", "active_orders"}
    if trading:
        allowed.add("orders")
    if submission is not None:
        if not trading:
            raise AuthenticationRequired("Tiger requires dedicated PAPER authorization")
        allowed.add(submission.method)
        if submission.method == "place_order":
            allowed.update(("contract", "order_no", "preview_order"))

    class _PaperTradeClient(TradeClient):
        # The pinned SDK calls this private hook before converting missing
        # data.items to [] and dropping nextPageToken from get_open_orders.
        def _TradeClient__fetch_data(self, request):
            expected = None if trading and request._method == "accounts" else self._account
            if request._method not in allowed or request.biz_model.account != expected:
                raise GatewayError("unexpected Tiger read request")
            response = _checked_response(request._method, super()._TradeClient__fetch_data(request), trading)
            if trading and request._method in ("order_no", "preview_order", "place_order", "cancel_order"):
                data = response["data"]
                if (any(str(data[k]) != self._account for k in ("account", "accountId") if k in data)
                        or data.get("orders") or data.get("subIds") or data.get("sub_ids")
                        or (request._method == "place_order" and any(
                            str(data[k]) != str(request.biz_model.order_id) for k in ("orderId", "order_id") if k in data))):
                    raise GatewayError("conflicting Tiger order receipt")
            return response

        def _TigerOpenClient__do_post(self, request, url, query_string, headers, params):
            if not trading:
                return super()._TigerOpenClient__do_post(request, url, query_string, headers, params)
            # Pin the last hop after OAuth. Never redirect or retry a PAPER write.
            if (url != "https://openapi.tigerfintech.com/gateway" or query_string
                    or params.get("method") != request._method or request._method not in allowed
                    or not headers.get("Authorization", "").startswith("Bearer ")
                    or (request._method != "accounts"
                        and json.loads(params["biz_content"]).get("account") != self._account)):
                raise GatewayError("invalid Tiger PAPER request")
            if request._method in ("place_order", "cancel_order"):
                submission.begin(request._method)
            response = httpx.post(url, headers=headers, content=json.dumps(params).encode(),
                                  follow_redirects=False, trust_env=False, timeout=15)
            if response.status_code != 200:
                raise GatewayError("Tiger PAPER service unavailable")
            return response.content

    logger = logging.Logger("gateway.tiger")
    logger.disabled = True
    logger.propagate = False
    with tempfile.TemporaryDirectory() as empty:
        config = TigerOpenClientConfig(enable_dynamic_domain=False, props_path=empty)
        config.account = credentials["paper_account"]
        if credentials.get("auth") == "oauth2" or trading:
            from tigeropen.auth.oauth2 import OAuth2Authentication
            from ..tiger_oauth import authentication

            config.authentication = authentication(directory, paper_trading=True) if trading else authentication(directory)
            if not isinstance(config.authentication, OAuth2Authentication):
                raise AuthenticationRequired("Tiger requires local OAuth authorization")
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

    def _verified(self, policy: dict | None, submission: Submission | None = None):
        trading = self.name == "tiger_paper"
        credentials = read_private(self.path)
        account = credentials.get("paper_account")
        mode = "oauth2_paper" if trading else "oauth2"
        oauth = credentials.keys() == {"paper_account", "auth"} and credentials["auth"] == mode
        signed = not trading and credentials.keys() - {"token"} == {"paper_account", "tiger_id", "private_key"}
        if (not isinstance(account, str) or not re.fullmatch(r"[0-9]{17}", account)
                or not (oauth or signed)
                or any(not isinstance(v, str) or not v.strip() for v in credentials.values())):
            raise AuthenticationRequired("configure Tiger paper credentials in private tiger.json")
        identity = {"account_ref": account_reference(self.name, account),
                    "broker_account_id": account, "broker": self.name,
                    "environment": "SIMULATE", "market": "CN"}
        if policy is not None and (any(policy.get(k) != v for k, v in identity.items())
                                   or (not trading and (policy.get("execution_enabled") or policy.get("allowed_run_id")))):
            raise AuthenticationRequired("Tiger requires a matching local paper policy")
        client = (_client(credentials, self.path.parent, submission) if submission
                  else _client(credentials, self.path.parent))
        # A filtered profile list cannot prove the grant excludes other accounts.
        profiles = client.get_managed_accounts() if trading else client.get_managed_accounts(account=account)
        matches = [row for row in profiles if str(row.account) == account]
        if len(matches) != 1 or matches[0].account_type != "PAPER" or (oauth and len(profiles) != 1):
            raise AuthenticationRequired("Tiger did not confirm the selected PAPER account")
        return client, identity

    def _read(self, operation: str, policy: dict | None = None, history_since: str | None = None):
        trading = self.name == "tiger_paper"
        if history_since is not None and not trading:
            raise GatewayError("Tiger read-only sync cannot reconcile historical orders")
        try:
            if operation != "accounts" and not policy:
                raise AuthenticationRequired("Tiger requires a selected paper account")
            client, identity = self._verified(policy)
            account = identity["broker_account_id"]
            if operation == "accounts":
                return [dict(identity, name="老虎证券 · 沪深模拟" if trading else "老虎证券 · 沪深模拟（只读）")]
            if operation == "orders":
                return paper_orders(client, account, history_since) if trading else _orders(client, account)

            balance, cash, positions = _holdings(client, account)
            orders = paper_orders(client, account, history_since) if trading else _orders(client, account)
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


class TigerPaperBroker(TigerBroker):
    name = "tiger_paper"

    def _execute(self, policy: dict, submission: Submission, identifier: str, payload: dict, previous=None):
        try:
            if not policy.get("allowed_run_id") or (
                    submission.method == "place_order" and policy.get("execution_enabled") is not True):
                raise AuthenticationRequired("Tiger PAPER requires a local run authorization")
            client, identity = self._verified(policy, submission)
            if submission.method == "place_order":
                result = submit_limit(client, policy, payload, identifier)
            else:
                result = submit_cancel(client, identity["broker_account_id"], identifier, payload, previous)
            if not submission.sent:
                raise UnknownOrder("missing Tiger submission confirmation")
            return result
        except BrokerRejected:
            raise
        except Exception as exc:
            if submission.sent:
                raise UnknownOrder("Tiger PAPER receipt uncertain; reconcile before retry") from None
            if isinstance(exc, GatewayError):
                raise
            raise GatewayError("Tiger PAPER validation failed before submission") from None

    async def place_order(self, policy: dict, payload: dict, command_id: str, before_submit=None) -> dict:
        gate = Submission("place_order", before_submit)
        return await gate.run(self._execute, policy, gate, command_id, payload)

    async def cancel_order(self, policy: dict, order_id: str, before_submit=None, *, original=None, previous=None) -> dict:
        if (not original or not previous or original.get("run_id") != policy.get("allowed_run_id")
                or original.get("account_ref") != policy.get("account_ref")
                or original.get("binding_epoch", 1) != policy.get("binding_epoch")
                or previous.get("order_id") != order_id or previous.get("status") != "accepted"):
            raise BrokerRejected("missing active Tiger PAPER cancellation target")
        gate = Submission("cancel_order", before_submit)
        return await gate.run(self._execute, policy, gate, order_id, original, previous)
