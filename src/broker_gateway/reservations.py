"""CN simulation order reservations, derived from a fresh account and the journal."""
from __future__ import annotations

import json
from collections import defaultdict
from decimal import Decimal

from .adapters.futu import normalize_symbol, stock_id
from .config import decimal_value
from .errors import GatewayError


def _symbol(symbol: str) -> str:
    if not isinstance(symbol, str):
        raise GatewayError("invalid working order symbol")
    return normalize_symbol(stock_id(symbol, "CN") if symbol.isdigit() else symbol, "CN")


def validated_fill(order: dict) -> Decimal:
    """Never commit shares without a usable cumulative execution price."""
    filled = decimal_value(order.get("cum_qty", 0))
    if filled < 0 or filled != filled.to_integral_value():
        raise GatewayError("invalid cumulative share quantity")
    if filled:
        decimal_value(order.get("avg_fill_price"), True)
    return filled


def check_report(payload: dict, previous: dict, order: dict) -> None:
    """Only reconcile a consistent identity with a non-decreasing fill."""
    qty = decimal_value(payload["quantity"], True)
    filled = validated_fill(order)
    before = decimal_value(previous.get("result", {}).get("filled_qty", 0))
    if (
        not order.get("order_id")
        or (previous.get("order_id") and str(previous["order_id"]) != str(order["order_id"]))
        or ("symbol" in order and _symbol(order["symbol"]) != _symbol(payload["symbol"]))
        or ("side" in order and order["side"] != (1 if payload["side"] == "BUY" else 2))
        or ("price" in order and decimal_value(order["price"]) != decimal_value(payload["limit_price"]))
        or decimal_value(order.get("qty", qty)) != qty
        or not before <= filled <= qty
        or (order["status"] in (3, 7) and not 0 < filled < qty)
        or (order["status"] == 4 and filled != qty)
        or (order["status"] in (1, 2, 5, 6) and filled != 0)
    ):
        raise GatewayError("inconsistent broker order report")


def settlement_observations(snapshot: dict, commands: list[dict]) -> dict[str, int | None]:
    """Measure unsettled shares only when no pending sale can affect availability."""
    selling = {_symbol(order["symbol"]) for order in snapshot["orders"] if order.get("side") == 2 and order.get("symbol")}
    for row in commands:
        command = json.loads(row["command_json"])
        if command["operation"] == "place_order" and command["payload"]["side"] == "SELL":
            selling.add(_symbol(command["payload"]["symbol"]))
    observations = {}
    for position in snapshot["positions"]:
        security = position["stock_id"]
        qty = decimal_value(position["qty"])
        available = decimal_value(position["available_qty"])
        if min(qty, available) < 0 or qty != qty.to_integral_value() or available != available.to_integral_value():
            raise GatewayError("invalid CN position quantity")
        observations[security] = None if _symbol(security) in selling else max(0, int(qty - available))
    return observations


def order_resources(snapshot: dict, commands: list[dict]) -> tuple[Decimal, dict[str, Decimal], Decimal]:
    """Return spendable cash, sellable shares and outstanding buy exposure."""
    local = {}
    for row in commands:
        if row["state"] != "accepted":
            raise GatewayError("local order outcome requires reconciliation")
        command = json.loads(row["command_json"])
        if command["operation"] == "cancel_order":
            continue  # The placement remains reserved until terminal confirmation.
        result = json.loads(row["result_json"])
        order_id = str(result.get("order_id") or "")
        if not order_id or order_id in local:
            raise GatewayError("ambiguous accepted order identity")
        local[order_id] = command["payload"], result.get("result", {}).get("filled_qty", 0)

    # The broker's available amounts already reflect freezes. Supplement only
    # the shortfall for listed orders, then separately reserve missing receipts.
    listed_buy = missing_buy = Decimal(0)
    listed_sell, missing_sell = defaultdict(Decimal), defaultdict(Decimal)
    seen = set()
    for order in snapshot["orders"]:
        order_id = str(order.get("order_id") or "")
        if not order_id or order_id in seen:
            raise GatewayError("ambiguous broker order identity")
        seen.add(order_id)
        payload, _ = local.pop(order_id, ({}, 0))
        side = {1: "BUY", 2: "SELL"}.get(order.get("side"), payload.get("side"))
        qty = decimal_value(order.get("qty", payload.get("quantity")), True)
        remaining = qty - validated_fill(order)
        if (not 0 < remaining <= qty or side not in ("BUY", "SELL")
                or (remaining < qty) != (order["status"] == 3)):
            raise GatewayError("invalid working order")
        symbol = _symbol(order.get("symbol", payload.get("symbol", "")))
        if side == "BUY":
            listed_buy += remaining * decimal_value(order.get("price", payload.get("limit_price")), True)
        else:
            listed_sell[symbol] += remaining

    for payload, filled in local.values():
        remaining = decimal_value(payload["quantity"], True) - decimal_value(filled)
        if remaining <= 0:
            raise GatewayError("invalid outstanding order quantity")
        if payload["side"] == "BUY":
            missing_buy += remaining * decimal_value(payload["limit_price"], True)
        else:
            missing_sell[_symbol(payload["symbol"])] += remaining

    frozen = decimal_value(snapshot.get("frozen_cash", 0))
    cash = decimal_value(snapshot["cash"]) - max(0, listed_buy - frozen) - missing_buy
    sellable = {}
    for position in snapshot["positions"]:
        symbol = _symbol(position["stock_id"])
        if symbol in sellable:
            raise GatewayError("ambiguous broker position")
        available = decimal_value(position["available_qty"])
        unsettled = decimal_value(position.get("unsettled_qty", 0))
        unfrozen = decimal_value(position["qty"]) - unsettled - listed_sell[symbol]
        sellable[symbol] = max(Decimal(0), min(available, unfrozen) - missing_sell[symbol])
    return max(Decimal(0), cash), sellable, listed_buy + missing_buy
