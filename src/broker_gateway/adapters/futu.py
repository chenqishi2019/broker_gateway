"""Futunn WebAPI simulation adapter, verified against official December 2026 docs."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import quote

import httpx

from ..config import account_reference, decimal_value, parse_time, utc_now
from ..errors import AuthenticationRequired, BrokerRejected, GatewayError, UnknownOrder
from ..oauth import FUTU_HOST, OAuthSession

MARKETS = {1: "HK", 3: "CN", 100: "US"}


def confirmed_order_id(value: object) -> str:
    # A usable receipt must also be valid for the simulation cancel route.
    if not re.fullmatch(r"[1-9][0-9]*", str(value)):
        raise UnknownOrder("missing or invalid broker order identity")
    return str(value)


def normalize_symbol(symbol: str, market: str) -> str:
    if symbol.endswith(".XSHE"):
        symbol = "SZ." + symbol[:-5]
    elif symbol.endswith(".XSHG"):
        symbol = "SH." + symbol[:-5]
    prefix, sep, bare = symbol.partition(".")
    if not sep:
        raise GatewayError("symbol must include an explicit market prefix")
    allowed = {"CN": {"SH", "SZ"}, "HK": {"HK"}, "US": {"US"}}
    if prefix not in allowed.get(market, set()):
        raise GatewayError("symbol market does not match authorized account")
    if market in ("CN", "HK") and not re.fullmatch(r"\d{5,6}", bare):
        raise GatewayError("invalid equity symbol")
    if market == "US" and not re.fullmatch(r"[A-Z][A-Z.\-]{0,14}", bare):
        raise GatewayError("only regular US equities are supported")
    return f"{prefix}.{bare}"


def stock_id(symbol: str, market: str) -> str:
    if market == "CN" and re.fullmatch(r"\d{6}", symbol):
        if symbol[0] in "569":
            return symbol + ".XSHG"
        if symbol[0] in "0123":
            return symbol + ".XSHE"
    return f"{market}.{symbol}"


class FutuBroker:
    name = "futu"

    def __init__(self, settings, client: httpx.AsyncClient | None = None):
        self.settings = settings
        self.client = client or httpx.AsyncClient(timeout=15, follow_redirects=False)
        self.oauth = OAuthSession(settings, self.client)

    def _allows_write(self, policy: dict, *, cancel: bool = False) -> bool:
        if policy.get("environment", "SIMULATE") != "SIMULATE" or policy.get("broker", self.name) != self.name:
            return False
        if not policy.get("futu_cn_simulate"):
            scopes = self.oauth.trade_permissions()
            return bool(scopes["trade_write"] and (cancel or scopes["trade_read"]))

        account_id = policy["broker_account_id"]
        ref = account_reference(self.name, account_id)
        if (policy["futu_cn_simulate"] is not True or not self.oauth.quote_only_login()
                or policy.get("broker") != self.name or policy.get("environment") != "SIMULATE"
                or policy.get("market") != "CN" or not re.fullmatch(r"[1-9][0-9]{0,19}", account_id)
                or policy.get("account_ref") != ref or not policy.get("allowed_run_id")
                or self.settings.policy(ref) != policy):
            return False
        # Pausing new orders must not strand a known order from the same binding.
        return cancel or bool(policy.get("execution_enabled") and not policy.get("futu_write_denied")
                              and policy.get("authorization_expires_at")
                              and parse_time(policy["authorization_expires_at"]) > datetime.now(timezone.utc))

    async def request(self, method: str, path: str, *, params=None, body=None, before_submit=None, policy=None) -> dict:
        if not re.fullmatch(r"/api/v1\.0/sim-trade/(?:accounts|[1-9][0-9]{0,19}/[a-z-]+(?:/[a-zA-Z0-9_-]+/cancel)?)", path):
            raise GatewayError("only simulation API routes are supported")
        try:
            token = await self.oauth.access_token()
        except httpx.HTTPError:
            raise GatewayError("broker token refresh temporarily unavailable") from None
        if method != "GET":
            cancel = path.endswith("/cancel")
            if not policy or not self._allows_write(policy, cancel=cancel):
                raise AuthenticationRequired("Futu trading permission is missing or unknown")
            route = re.fullmatch(r"/api/v1\.0/sim-trade/([1-9][0-9]{0,19})/orders(?:/[1-9][0-9]*/cancel)?", path)
            if (method != "POST" or not route or route[1] != policy["broker_account_id"]
                    or not body or MARKETS.get(body.get("market")) != policy["market"]):
                raise GatewayError("mutation does not match the selected simulation account")
        try:
            if before_submit is not None:
                before_submit()
            response = await self.client.request(method, FUTU_HOST + path, params=params, json=body, headers={"Authorization": "Bearer " + token})
            if response.status_code in (401, 403):
                if method == "POST" and (policy.get("futu_cn_simulate") or (
                        policy.get("market") == "CN" and policy.get("environment") == "SIMULATE"
                        and policy.get("account_ref") and policy.get("allowed_run_id"))):
                    ref = policy["account_ref"]
                    # A concurrent renewal must not hide a denied write.
                    with self.settings.policy_lock:
                        current = self.settings.policy(ref)
                        if dict(current, authorization_expires_at=None) == dict(policy, authorization_expires_at=None):
                            self.settings.set_policy(ref, dict(current, execution_enabled=False, futu_write_denied=True))
                raise AuthenticationRequired("broker authorization is unavailable")
            if response.status_code >= 500 or response.status_code in (301, 302, 307, 308):
                raise UnknownOrder("broker response is inconclusive")
            if response.status_code != 200:
                raise BrokerRejected("broker rejected the request")
            envelope = response.json()
        except (httpx.HTTPError, ValueError):
            raise UnknownOrder("broker response is unavailable; reconcile before retry") from None
        code = envelope.get("ret_code")
        if code != 0:
            if code in (-3, -9, -11, -13):
                raise BrokerRejected(f"broker rejected request (code {code})")
            raise UnknownOrder("broker business result requires reconciliation")
        if not isinstance(envelope.get("data"), dict):
            raise UnknownOrder("broker returned no account data")
        return envelope

    async def list_accounts(self) -> list[dict]:
        rows = (await self.request("GET", "/api/v1.0/sim-trade/accounts"))["data"].get("accounts", [])
        return [{"account_ref": account_reference(self.name, str(row["account_id"])), "broker_account_id": str(row["account_id"]), "broker": self.name, "environment": "SIMULATE", "market": MARKETS[row["market_id"]], "market_id": row["market_id"], "name": row.get("account_title", "Paper account")} for row in rows if row.get("market_id") in MARKETS]

    async def snapshot(self, policy: dict, history_since: str | None = None) -> dict:
        matches = [row for row in await self.list_accounts() if row["broker_account_id"] == policy["broker_account_id"]]
        if len(matches) != 1 or matches[0]["market"] != policy["market"]:
            raise AuthenticationRequired("selected simulation account is no longer available")
        account = matches[0]
        path = "/api/v1.0/sim-trade/" + quote(account["broker_account_id"], safe="")
        funds = (await self.request("GET", path + "/cash-info"))["data"]
        raw_positions = (await self.request("GET", path + "/positions", params={"market": account["market_id"]}))["data"]["positions"]
        positions = [{"stock_id": stock_id(row["symbol"], account["market"]), "symbol": row["symbol"], "qty": row["qty"], "available_qty": row["qty_avbl"], "avg_cost": row["cost_price"], "market_value": row.get("mv", "0")} for row in raw_positions]
        orders = await self.list_orders(policy, history_since)
        check_funds = (await self.request("GET", path + "/cash-info"))["data"]
        check_positions = (await self.request("GET", path + "/positions", params={"market": account["market_id"]}))["data"]["positions"]
        first_quantities = sorted((str(p["symbol"]), str(p["qty"]), str(p["qty_avbl"]), str(p["cost_price"])) for p in raw_positions)
        next_quantities = sorted((str(p["symbol"]), str(p["qty"]), str(p["qty_avbl"]), str(p["cost_price"])) for p in check_positions)
        if first_quantities != next_quantities or any(decimal_value(funds[k]) != decimal_value(check_funds[k]) for k in ("balance", "hold")):
            raise GatewayError("broker account changed while reading; retry synchronization")
        cash = str(max(decimal_value(funds["balance"]) - decimal_value(funds["hold"]), 0))
        snapshot = dict(account, cash=cash, cash_balance=funds["balance"], frozen_cash=funds["hold"], total_assets=funds["total_asset"], positions=positions, orders=orders, as_of=utc_now(), cumulative_fills_only=True)
        if policy.get("futu_write_denied") or (policy.get("execution_enabled") and not self._allows_write(policy)):
            snapshot["status"] = "auth_required"
        return snapshot

    async def list_orders(self, policy: dict, history_since: str | None = None) -> list[dict]:
        account_id = quote(policy["broker_account_id"], safe="")
        market_id = next((key for key, value in MARKETS.items() if value == policy["market"]), None)
        rows = (await self.request("GET", f"/api/v1.0/sim-trade/{account_id}/orders", params={"market": market_id}))["data"]["orders"]
        if history_since:
            start = datetime.fromisoformat(history_since).astimezone(timezone.utc)
            params = {"market": market_id, "time_begin": int(start.timestamp() * 1_000_000), "time_end": int(datetime.now(timezone.utc).timestamp() * 1_000_000), "page_size": 100}
            for _ in range(100):
                page = await self.request("GET", f"/api/v1.0/sim-trade/{account_id}/history-orders", params=params)
                rows.extend(page["data"]["orders"])
                pagination = page.get("pagination", {})
                if not pagination.get("has_more"):
                    break
                cursor = pagination.get("next_key")
                if not cursor or cursor == params.get("next_key"):
                    raise GatewayError("broker order pagination did not progress")
                params["next_key"] = cursor
            else:
                raise GatewayError("broker order history exceeds recovery limit")
        unique = {}
        for row in rows:
            key = confirmed_order_id(row.get("order_id"))
            if row.get("status") not in (1, 2, 3, 4, 5, 6, 7):
                raise GatewayError("unknown broker order status")
            if key in unique:
                previous = unique[key]
                for field in ("status", "side", "symbol", "text", "qty", "cum_qty", "price", "avg_fill_price"):
                    if field not in previous or field not in row:
                        continue
                    if field == "avg_fill_price" and not decimal_value(row.get("cum_qty", previous.get("cum_qty", 0))):
                        continue
                    left, right = previous[field], row[field]
                    if field in ("qty", "cum_qty", "price", "avg_fill_price"):
                        left, right = decimal_value(left), decimal_value(right)
                    if left != right:
                        raise GatewayError("broker order reports disagree; retry synchronization")
                row = {**previous, **row}
            unique[key] = row
        return list(unique.values())

    async def place_order(self, policy: dict, payload: dict, command_id: str, before_submit=None) -> dict:
        market_id = next(key for key, value in MARKETS.items() if value == policy["market"])
        symbol = normalize_symbol(payload["symbol"], policy["market"])
        body = {"market": market_id, "symbol": symbol, "order_type": 1, "order_side": 1 if payload["side"] == "BUY" else 2, "qty": payload["quantity"], "price": payload["limit_price"], "text": "bgw:" + command_id}
        result = (await self.request("POST", f"/api/v1.0/sim-trade/{quote(policy['broker_account_id'], safe='')}/orders", body=body, before_submit=before_submit, policy=policy))["data"]
        return {"order_id": confirmed_order_id(result.get("order_id")), "status": "accepted"}

    async def cancel_order(self, policy: dict, order_id: str, before_submit=None) -> dict:
        market_id = next(key for key, value in MARKETS.items() if value == policy["market"])
        result = (await self.request("POST", f"/api/v1.0/sim-trade/{quote(policy['broker_account_id'], safe='')}/orders/{quote(order_id, safe='')}/cancel", body={"market": market_id}, before_submit=before_submit, policy=policy))["data"]
        # Cancel acceptance is not a terminal order result; poll the order.
        if confirmed_order_id(result.get("order_id")) != order_id:
            raise UnknownOrder("cancellation receipt does not match the target")
        return {"order_id": order_id, "status": "accepted", "cancel_requested": True}

    async def close(self) -> None:
        await self.client.aclose()
