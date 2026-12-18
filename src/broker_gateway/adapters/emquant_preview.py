"""Inspect Eastmoney file-order fields in memory. No file or terminal access."""
from __future__ import annotations

import re
from decimal import Decimal

from ..config import account_reference
from ..errors import GatewayError


def _command(account_id: str, command: dict, operation: str) -> dict:
    if (not isinstance(account_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", account_id)
            or not isinstance(command, dict) or command.get("operation") != operation
            or command.get("account_ref") != account_reference("emquant", account_id)
            or not isinstance(command.get("command_id"), str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}", command["command_id"])
            or not isinstance(command.get("run_id"), str) or not command["run_id"].strip()
            or type(command.get("binding_epoch")) is not int or command["binding_epoch"] < 1
            or not isinstance(command.get("payload"), dict)):
        raise GatewayError("invalid Eastmoney preview command or account")
    return command["payload"]


def _number(value: str) -> Decimal:
    # Gateway wire values are decimal strings. Do not let the terminal round
    # prices or accept exponents, signs, digit separators or non-finite values.
    if not isinstance(value, str) or len(value) > 24 or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise GatewayError("invalid Eastmoney preview number")
    return Decimal(value)


def _limit(account_id: str, command: dict) -> dict:
    payload = _command(account_id, command, "place_order")
    if (payload.keys() != {"symbol", "side", "quantity", "limit_price"}
            or payload["side"] not in ("BUY", "SELL") or not isinstance(payload["symbol"], str)):
        raise GatewayError("expected a CN equity limit order")
    symbol = payload["symbol"]
    if symbol.endswith((".XSHG", ".XSHE")):
        symbol = ("SH." if symbol.endswith(".XSHG") else "SZ.") + symbol[:-5]
    if not re.fullmatch(r"(?:SH\.(?:60|68)|SZ\.(?:00|30))[0-9]{4}", symbol):
        raise GatewayError("unsupported Eastmoney equity symbol")
    quantity, price = _number(payload["quantity"]), _number(payload["limit_price"])
    if quantity <= 0 or quantity % 100 or price <= 0 or price % Decimal("0.01"):
        raise GatewayError("preview requires whole 100-share lots and a positive cent price")
    return {
        "sid": command["command_id"], "account_id": account_id,
        "symbol": symbol[:2] + "SE." + symbol[3:], "volume": int(quantity),
        "order_type": "1", "order_business(order_biz)": "1" if payload["side"] == "BUY" else "2",
        "price": price, "comment": "",
    }


def _orders(account_id: str, snapshot: dict) -> list[dict]:
    orders = snapshot.get("orders") if isinstance(snapshot, dict) else None
    if (not isinstance(orders, list)
            or any(not isinstance(row, dict) or row.get("account_id") != account_id
                   or not isinstance(row.get("sid"), str) for row in orders)):
        raise GatewayError("missing or mixed Eastmoney order snapshot")
    return orders


def preview_order(account_id: str, command: dict, snapshot: dict) -> dict:
    """Map a local intent to fields only. A day snapshot cannot prove global sid uniqueness."""
    fields = _limit(account_id, command)
    if any(row["sid"] == fields["sid"] for row in _orders(account_id, snapshot)):
        raise GatewayError("Eastmoney order sid already in use")
    return fields


def preview_cancel(account_id: str, scan_name: str, command: dict, original: dict, snapshot: dict) -> dict:
    """Only the original sid goes into the cancel fields, so check its full scope first."""
    payload = _command(account_id, command, "cancel_order")
    fields = _limit(account_id, original)
    sid = fields["sid"]
    if (not isinstance(scan_name, str) or not scan_name or scan_name.strip() != scan_name
            or not scan_name.isprintable() or payload != {"client_order_id": sid}
            or command["command_id"] == sid or command["run_id"] != original["run_id"]
            or command["binding_epoch"] != original["binding_epoch"]):
        raise GatewayError("cancellation does not match the original Eastmoney command")
    orders = _orders(account_id, snapshot)
    targets = [row for row in orders if row["sid"] == sid]
    if len(targets) != 1 or targets[0].get("scan_name") != scan_name:
        raise GatewayError("missing or ambiguous Eastmoney scanner order")
    target = targets[0]
    for key in ("cl_ord_id", "order_id"):
        value = target.get(key)
        if (not isinstance(value, str) or not value or value != value.strip() or value == "0"
                or not value.isprintable() or sum(row.get(key) == value for row in orders) != 1):
            raise GatewayError("unconfirmed Eastmoney order identity")
    status, filled = target.get("status"), _number(target.get("filled_volume"))
    if (type(status) is not int or status not in (1, 2)
            or type(target.get("order_type")) is not int or target["order_type"] != 1
            or type(target.get("order_business")) is not int
            or target["order_business"] != int(fields["order_business(order_biz)"])
            or target.get("symbol") != fields["symbol"] or _number(target.get("price")) != fields["price"]
            or _number(target.get("volume")) != fields["volume"]
            or filled != int(filled) or filled >= fields["volume"] or (status == 1) != (filled == 0)):
        raise GatewayError("Eastmoney order is not a matching working limit order")
    return {"sid": sid, "comment": ""}
