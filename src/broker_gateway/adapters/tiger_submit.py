"""One-shot Tiger PAPER mutations. The engine owns risk, journaling and reconciliation."""
from __future__ import annotations

import asyncio
import re
from decimal import Decimal

from ..config import decimal_value
from ..errors import BrokerRejected, GatewayError, UnknownOrder
from ..reservations import check_report
from .futu import normalize_symbol, stock_id
from .tiger_orders import paper_orders


class Submission:
    def __init__(self, method: str, before_submit):
        if method not in ("place_order", "cancel_order") or not callable(before_submit):
            raise GatewayError("missing Tiger submission guard")
        self.method = method
        self.before_submit = before_submit
        self.sent = False
        self.closed = False

    async def run(self, worker, *args):
        try:
            return await asyncio.to_thread(worker, *args)
        finally:
            # Cancelling a coroutine does not automatically stop its SDK thread.
            self.closed = True

    def begin(self, method: str) -> None:
        if self.sent or self.closed or self.method != method:
            raise GatewayError("unexpected Tiger mutation")
        self.before_submit()
        if self.closed:
            raise GatewayError("Tiger submission interrupted")
        self.sent = True


def _tick(contract, price: Decimal) -> Decimal:
    if not contract.tick_sizes:
        return decimal_value(contract.min_tick, True)
    ticks = []
    for band in contract.tick_sizes:
        kind = band["type"]
        if kind not in ("OPEN", "CLOSED", "OPEN_CLOSED", "CLOSED_OPEN"):
            raise GatewayError("unsupported Tiger tick band")
        low = decimal_value(band["begin"])
        high = Decimal("Infinity") if band["end"] == "Infinity" else decimal_value(band["end"])
        if ((price > low or (price == low and kind.startswith("CLOSED")))
                and (price < high or (price == high and kind.endswith("CLOSED")))):
            ticks.append(decimal_value(band["tick_size"], True))
    if len(ticks) != 1:
        raise GatewayError("ambiguous Tiger price increment")
    return ticks[0]


def receipt(value, expected: str | None = None) -> dict:
    order_id = str(value)
    if not re.fullmatch(r"[1-9][0-9]*", order_id) or (expected is not None and expected != order_id):
        raise UnknownOrder("unconfirmed Tiger order identity")
    return {"status": "accepted", "order_id": order_id}


def submit_limit(client, policy: dict, payload: dict, command_id: str) -> dict:
    account = policy["broker_account_id"]
    symbol = normalize_symbol(payload["symbol"], "CN")
    code = symbol[3:]
    side = payload["side"]
    qty = decimal_value(payload["quantity"], True)
    price = decimal_value(payload["limit_price"], True)
    if (not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", command_id)
            or not re.fullmatch(r"(?:00|30|60|68)[0-9]{4}", code)
            or normalize_symbol(stock_id(code, "CN"), "CN") != symbol
            or symbol not in policy["allowed_symbols"] or side not in ("BUY", "SELL")
            or qty != qty.to_integral_value() or decimal_value(float(price), True) != price):
        raise BrokerRejected("unsupported Tiger PAPER order")
    contract = client.get_contract(symbol=code, sec_type="STK", currency="CNH")
    if (not contract or contract.symbol != code or contract.market != "CN"
            or contract.sec_type != "STK" or contract.currency != "CNH"
            or type(contract.status) is not int or contract.status != 1
            or (side == "BUY" and contract.close_only is not False)
            or decimal_value(contract.lot_size, True) != 100 or qty % 100
            or price % _tick(contract, price)):
        raise BrokerRejected("invalid Tiger PAPER contract, lot or price increment")
    order = client.create_order(account=account, contract=contract, action=side, order_type="LMT",
                                quantity=int(qty), limit_price=float(price), time_in_force="DAY",
                                outside_rth=False, user_mark="bgw:" + command_id)
    if not order or not re.fullmatch(r"[1-9][0-9]*", str(order.order_id)):
        raise BrokerRejected("Tiger order sequence unavailable")
    preview = client.preview_order(order)
    if (not isinstance(preview, dict) or preview.get("is_pass") is not True
            or str(preview.get("account", account)) != account):
        raise BrokerRejected("Tiger PAPER order preview did not pass")
    return receipt(client.place_order(order))


def submit_cancel(client, account: str, order_id: str, original: dict, previous: dict) -> dict:
    if not isinstance(order_id, str) or not re.fullmatch(r"[1-9][0-9]*", order_id):
        raise BrokerRejected("invalid Tiger cancellation target")
    targets = [o for o in paper_orders(client, account, None) if o["order_id"] == order_id]
    if len(targets) != 1 or targets[0].get("text") != "bgw:" + original["command_id"]:
        raise BrokerRejected("Tiger PAPER working order identity not confirmed")
    check_report(original["payload"], previous, targets[0])
    confirmed = client.cancel_order(account=account, id=int(order_id))
    return dict(receipt(confirmed, order_id), cancel_requested=True)
