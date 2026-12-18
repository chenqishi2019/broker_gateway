"""Offline inspection of Eastmoney Quant CSV exports, never a trading authorization.

Field names and enums follow the 18.cn file-order guide. This export format
contains no account-environment indicator or shared snapshot sequence.
"""
from __future__ import annotations

import csv
import io
import re
from decimal import Decimal, localcontext

from ..errors import GatewayError


_IDENTITY = ("sid", "scan_name", "cl_ord_id", "order_id", "symbol", "order_business")
_REQUIRED = {
    "cash.csv": ("available", "balance", "order_frozen", "nav"),
    "position.csv": ("symbol", "side", "volume", "volume_today", "available_now", "vwap", "market_value"),
    "order_status.csv": (*_IDENTITY, "order_type", "status", "price", "volume",
                         "filled_volume", "filled_vwap", "filled_amount"),
    "execution_report.csv": (*_IDENTITY, "exec_id", "exec_type", "volume", "price", "amount"),
}
_HEADER = {
    "order_frozen": "order_frozen(ord_frozen)",
    "volume_today": "volume_today(vol_today)",
    "available_now": "available_now(avl_now)",
    "market_value": "market_value(market_val)",
    "order_business": "order_business(order_biz)",
    "filled_volume": "filled_volume(filled_vol)",
    "filled_vwap": "filled_vwap(filledvwap)",
    "filled_amount": "filled_amount(filled_amt)",
}


def _rows(name: str, raw: bytes, account_id: str):
    if not isinstance(raw, bytes) or not raw or b"\x00" in raw:
        raise GatewayError("invalid Eastmoney CSV bytes")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, [])
    fields = ("account_id", *_REQUIRED[name])
    titles = [_HEADER.get(field, field) for field in fields]
    if (not all(field and field == field.strip() for field in header)
            or len(set(header)) != len(header) or not set(titles).issubset(header)
            or set(header).intersection(_HEADER)):
        raise GatewayError("missing or ambiguous Eastmoney CSV headers")
    indexes = [header.index(title) for title in titles]
    for values in reader:
        if len(values) != len(header):
            raise GatewayError("incomplete Eastmoney CSV row")
        row = {key: values[index] for key, index in zip(fields, indexes)}
        if row.pop("account_id") != account_id:
            raise GatewayError("Eastmoney CSV account mismatch")
        yield row


def _number(value: str, *, whole: bool = False, positive: bool = False) -> Decimal:
    if not re.fullmatch(r"[0-9]{1,18}(?:\.[0-9]{1,16})?", value):
        raise GatewayError("invalid Eastmoney numeric field")
    number = Decimal(value)
    if (whole and number != number.to_integral_value()) or (positive and not number):
        raise GatewayError("invalid Eastmoney price or quantity")
    return number.to_integral_value() if whole else number


def _cash(rows) -> dict:
    row = next(rows, None)
    if row is None or next(rows, None) is not None:
        raise GatewayError("expected one Eastmoney cash record")
    values = {key: _number(value) for key, value in row.items()}
    if values["available"] + values["order_frozen"] > values["balance"]:
        raise GatewayError("inconsistent Eastmoney balances")
    return {key: format(value, "f") for key, value in values.items()}


def _stock(symbol: str) -> str:
    if not re.fullmatch(r"(?:SHSE\.(?:60|68)|SZSE\.(?:00|30))[0-9]{4}", symbol):
        raise GatewayError("unsupported Eastmoney security")
    return symbol


def _positions(rows) -> list[dict]:
    positions = {}
    for row in rows:
        symbol = _stock(row["symbol"])
        qty, today, available = (_number(row[k], whole=True) for k in
                                 ("volume", "volume_today", "available_now"))
        if symbol in positions or row["side"] != "1" or available + today > qty:
            raise GatewayError("inconsistent Eastmoney long position")
        positions[symbol] = {
            "symbol": symbol, "side": 1, "volume": str(qty), "volume_today": str(today),
            "available_now": str(available), "vwap": format(_number(row["vwap"]), "f"),
            "market_value": format(_number(row["market_value"]), "f"),
        }
    return list(positions.values())


def _orders(rows, account_id: str) -> dict[str, dict]:
    orders, sids, counters = {}, set(), set()
    for row in rows:
        symbol = _stock(row["symbol"])
        key, counter, sid, scan = (row[k] for k in ("cl_ord_id", "order_id", "sid", "scan_name"))
        if (not key or key in orders or (sid and sid in sids) or (counter and counter in counters)
                or any(v != v.strip() or (v and not v.isprintable()) for v in (key, counter, sid, scan))
                or row["order_type"] != "1" or row["order_business"] not in ("1", "2")):
            raise GatewayError("ambiguous or unsupported Eastmoney limit order")
        qty = _number(row["volume"], whole=True, positive=True)
        filled = _number(row["filled_volume"], whole=True)
        price = _number(row["price"], positive=True)
        avg, amount = _number(row["filled_vwap"]), _number(row["filled_amount"])
        status = int(_number(row["status"], whole=True))
        if (status not in (1, 2, 3, 5, 8, 10, 12)
                or (not counter and status not in (8, 10))
                or (status in (1, 8, 10) and filled)
                or (status == 2 and not filled)
                or (status == 3 and filled != qty)
                or (status != 3 and filled >= qty)
                or bool(avg) != bool(filled) or bool(amount) != bool(filled)):
            raise GatewayError("inconsistent Eastmoney order status or fills")
        orders[key] = {
            "account_id": account_id, "sid": sid, "scan_name": scan, "cl_ord_id": key,
            "order_id": counter, "symbol": symbol, "order_type": 1,
            "order_business": int(row["order_business"]), "status": status,
            "price": format(price, "f"), "volume": str(qty), "filled_volume": str(filled),
            "filled_vwap": format(avg, "f"), "filled_amount": format(amount, "f"),
        }
        sids.add(sid)
        counters.add(counter)
    return orders


def _executions(rows, orders: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    fills, rejected, seen = [], [], {}
    totals = {key: (0, Decimal(0)) for key in orders}
    for row in rows:
        key, exec_id = row["cl_ord_id"], row["exec_id"]
        order = orders.get(key)
        if (not order or not exec_id or not exec_id.isprintable() or exec_id != exec_id.strip()
                or any(row[field] != str(order[field]) for field in _IDENTITY)
                or row["exec_type"] not in ("15", "19")):
            raise GatewayError("unmatched Eastmoney execution report")
        if exec_id in seen:
            if seen[exec_id] != row:
                raise GatewayError("conflicting Eastmoney execution identity")
            continue
        seen[exec_id] = row
        report = {field: order[field] for field in ("sid", "cl_ord_id", "order_id", "symbol", "order_business")}
        report.update(exec_id=exec_id, exec_type=int(row["exec_type"]))
        if report["exec_type"] == 19:
            rejected.append(report)
            continue
        qty = _number(row["volume"], whole=True, positive=True)
        price, amount = _number(row["price"], positive=True), _number(row["amount"], positive=True)
        limit = Decimal(order["price"])
        if (price * qty != amount or (order["order_business"] == 1 and price > limit)
                or (order["order_business"] == 2 and price < limit)):
            raise GatewayError("inconsistent Eastmoney execution amount or price")
        count, value = totals[key]
        totals[key] = count + int(qty), value + amount
        fills.append(dict(report, volume=str(qty), price=format(price, "f"), amount=format(amount, "f")))
    for key, (count, value) in totals.items():
        order = orders[key]
        avg = Decimal(order["filled_vwap"])
        # Allow at most half a reported decimal unit of VWAP rounding, capped
        # at half a cent. Never round the amounts or share counts to reconcile.
        tolerance = min(Decimal("0.01"), Decimal(1).scaleb(avg.as_tuple().exponent)) / 2
        if (count != int(order["filled_volume"]) or value != Decimal(order["filled_amount"])
                or abs(avg * count - value) > tolerance * count):
            raise GatewayError("incomplete or inconsistent Eastmoney fills")
    return fills, rejected


def parse_snapshot(files: dict[str, bytes], account_id: str) -> dict:
    """Parse only the supplied exports. The returned IDs must remain local."""
    if (not isinstance(files, dict) or files.keys() != _REQUIRED.keys()
            or not isinstance(account_id, str) or not account_id or not account_id.isprintable()
            or account_id.strip() != account_id):
        raise GatewayError("expected one local account and four Eastmoney exports")
    try:
        with localcontext() as context:
            context.prec = 80
            rows = {name: _rows(name, data, account_id) for name, data in files.items()}
            cash = _cash(rows["cash.csv"])
            positions = _positions(rows["position.csv"])
            orders = _orders(rows["order_status.csv"], account_id)
            fills, rejections = _executions(rows["execution_report.csv"], orders)
            return dict(cash=cash, positions=positions, orders=list(orders.values()),
                        executions=fills, cancel_rejections=rejections)
    except (UnicodeError, csv.Error, ArithmeticError, ValueError):
        raise GatewayError("invalid Eastmoney CSV encoding or contents") from None
