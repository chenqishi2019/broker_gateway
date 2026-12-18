"""Read-only Tiger PAPER order reconciliation for CN equities."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from itertools import chain

from ..config import decimal_value, parse_time
from ..errors import GatewayError


# tigeropen 3.9.5 common.util.order_utils.get_order_status defaults unknown
# values to PENDING_NEW. Only accept explicit, recognized raw states.
_RAW_STATES = {
    "PENDING_NEW": ("PendingNew", "PENDING_NEW"),
    "NEW": (-1, "Initial", "NEW", "New"),
    "HELD": (2, 5, 8, "Submitted", "PendingSubmit", "HELD", "Held"),
    "PARTIALLY_FILLED": ("PartiallyFilled", "PARTIALLY_FILLED"),
    "PENDING_CANCEL": (3, "PendingCancel", "PENDING_CANCEL"),
    "CANCELLED": (4, "Cancelled", "CANCELLED"),
    "FILLED": (6, "Filled", "FILLED"),
    "REJECTED": (7, "Inactive", "REJECTED"),
}
_RAW_TO_STATE = {value: state for state, values in _RAW_STATES.items() for value in values}


def _status(state: str, qty: int, filled: int) -> int:
    if 0 <= filled < qty:
        if state == "CANCELLED":
            return 7 if filled else 5
        if state == "PENDING_CANCEL":
            return 3 if filled else 2
        if state == "PARTIALLY_FILLED" and filled:
            return 3
        if not filled:
            if state in ("PENDING_NEW", "NEW", "HELD"):
                return 2
            if state == "REJECTED":
                return 6
    elif state == "FILLED" and qty == filled and qty > 0:
        return 4
    # SDK EXPIRED also means Invalid (-2), not a confirmed cancellation.
    raise GatewayError("inconsistent Tiger order status or quantity")


def check_order_page(method: str, data: dict) -> None:
    """Check raw orders before SDK conversion can hide inconsistent states."""
    from .tiger import _shares

    if method not in ("active_orders", "orders") or not isinstance(data, dict):
        raise GatewayError("unexpected Tiger response type")
    items, token = data.get("items"), data.get("nextPageToken")
    if (not isinstance(items, list) or "next_page_token" in data
            or (token not in (None, "") and
                (method != "orders" or not isinstance(token, str) or not token.strip() or not items))):
        raise GatewayError("incomplete Tiger response page")
    for item in items:
        if (not isinstance(item, dict) or type(item.get("status")) not in (int, str)
                or item["status"] not in _RAW_TO_STATE
                or any(alias in item for alias in ("quantity", "filled", "user_mark"))):
            raise GatewayError("invalid Tiger response order")
        state = _RAW_TO_STATE[item["status"]]
        cancel = item.get("cancelStatus")
        if (cancel not in (None, "NONE", "RECEIVED", "FAILED")
                or (state == "CANCELLED" and cancel in ("RECEIVED", "FAILED"))):
            raise GatewayError("inconsistent Tiger cancellation status")
        qty, filled = _shares(item.get("totalQuantity")), _shares(item.get("filledQuantity"))
        # The SDK derives PARTIALLY_FILLED from HELD, but also coerces
        # *any* fully executed quantity to FILLED, even if raw status disagrees.
        if state == "HELD" and filled:
            state = "PARTIALLY_FILLED"
        if _status(state, qty, filled) > 3 and method == "active_orders":
            raise GatewayError("terminal order in Tiger response for active orders")
        if state == "PARTIALLY_FILLED":
            # 3.9.5 only derives this enum from HELD plus nonzero filled shares.
            item["status"] = "Submitted"


def _report(row, account: str, working: bool) -> dict:
    from .tiger import _shares, _symbol

    symbol = _symbol(row, account)
    order_id = str(row.id)  # Global ID, never the account-specific order_id.
    if (not re.fullmatch(r"[1-9][0-9]*", order_id)
            or row.order_type != "LMT" or row.action not in ("BUY", "SELL")
            or row.quantity_scale or row.filled_scale):
        raise GatewayError("unsupported Tiger order")
    qty, filled = _shares(row.quantity), _shares(row.filled)
    status = _status(row.status.name, qty, filled)
    if working and status > 3:
        raise GatewayError("terminal Tiger order reported as active")
    price = decimal_value(row.limit_price, True)
    avg = decimal_value(row.avg_fill_price, True) if filled else 0
    if not filled and row.avg_fill_price is not None and decimal_value(row.avg_fill_price):
        raise GatewayError("Tiger order has a fill price without fills")
    report = {
        "order_id": order_id, "symbol": symbol, "side": 1 if row.action == "BUY" else 2,
        "qty": str(qty), "cum_qty": str(filled), "price": str(price),
        "avg_fill_price": str(avg), "status": status,
    }
    mark = getattr(row, "user_mark", None)
    if mark is not None and not isinstance(mark, str):
        raise GatewayError("invalid Tiger order remark")
    if mark and mark.startswith("bgw:"):
        if not re.fullmatch(r"bgw:[A-Za-z0-9_.:-]{1,80}", mark):
            raise GatewayError("invalid Tiger order marker")
        report["text"] = mark
    return report


def _history(client, account: str, since: str):
    start = int(parse_time(since).timestamp() * 1000)
    end = int(datetime.now(timezone.utc).timestamp() * 1000) + 1  # Exclusive.
    if not 0 < start < end:
        raise GatewayError("invalid Tiger order history interval")
    token, seen = "", set()
    for _ in range(100):
        page = client.get_orders(account=account, market="CN", sec_type="STK",
                                 start_time=start, end_time=end, limit=300, page_token=token)
        if not isinstance(getattr(page, "result", None), list) or not hasattr(page, "next_page_token"):
            raise GatewayError("missing Tiger order history page")
        yield from page.result
        token = page.next_page_token
        if token in (None, ""):
            return
        if not isinstance(token, str) or not token.strip() or token in seen or not page.result:
            raise GatewayError("Tiger order pagination did not progress")
        seen.add(token)
    raise GatewayError("Tiger order history exceeds recovery limit")


def paper_orders(client, account: str, history_since: str | None) -> list[dict]:
    """Merge consistent active/history reports. A missing order has no implied outcome."""
    working = client.get_open_orders(account=account, market="CN", sec_type="STK")
    if not isinstance(working, list):
        raise GatewayError("missing Tiger working orders")
    history = () if history_since is None else _history(client, account, history_since)
    orders, markers = {}, {}
    for index, row in enumerate(chain(working, history)):
        report = _report(row, account, index < len(working))
        key = report["order_id"]
        marker = report.get("text")
        if marker and markers.setdefault(marker, key) != key:
            raise GatewayError("ambiguous Tiger order marker")
        if key in orders:
            previous = orders[key]
            for field in ("price", "avg_fill_price"):
                if decimal_value(previous[field]) == decimal_value(report[field]):
                    report[field] = previous[field]
            if previous != report:
                raise GatewayError("Tiger order reports disagree during sync")
        orders[key] = report
    return list(orders.values())
