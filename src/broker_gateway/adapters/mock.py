"""Persistent local test broker. Never describes itself as a brokerage simulator."""
from __future__ import annotations

from ..config import account_reference, decimal_value, read_private, secure_write, utc_now
from ..errors import BrokerRejected
from .futu import normalize_symbol, stock_id


class MockBroker:
    name = "mock"

    def __init__(self, settings):
        self.path = settings.directory / "mock-account.json"
        self.data = read_private(self.path) or {"cash": "1000000", "positions": {}, "orders": []}

    async def list_accounts(self) -> list[dict]:
        return [{"account_ref": account_reference("mock", "mock-cn"), "broker_account_id": "mock-cn", "broker": "mock", "environment": "SIMULATE", "market": "CN", "name": "LOCAL MOCK — not a broker account"}]

    async def snapshot(self, policy: dict, history_since: str | None = None) -> dict:
        return dict((await self.list_accounts())[0], cash=self.data["cash"], cash_balance=self.data["cash"], frozen_cash="0", positions=list(self.data["positions"].values()), orders=list(self.data["orders"]), as_of=utc_now(), cumulative_fills_only=True, is_mock=True)

    async def list_orders(self, policy: dict, history_since: str | None = None) -> list[dict]:
        return list(self.data["orders"])

    async def place_order(self, policy: dict, payload: dict, command_id: str, before_submit=None) -> dict:
        if before_submit is not None:
            before_submit()
        symbol = normalize_symbol(payload["symbol"], policy["market"])
        sid = stock_id(symbol.split(".", 1)[1], policy["market"])
        qty, price = decimal_value(payload["quantity"], True), decimal_value(payload["limit_price"], True)
        position = self.data["positions"].get(sid, {"stock_id": sid, "symbol": symbol, "qty": "0", "available_qty": "0", "avg_cost": "0"})
        cash, old_qty = decimal_value(self.data["cash"]), decimal_value(position["qty"])
        if payload["side"] == "BUY":
            if cash < qty * price:
                raise BrokerRejected("insufficient mock cash")
            self.data["cash"] = str(cash - qty * price)
            position["avg_cost"] = str((old_qty * decimal_value(position["avg_cost"]) + qty * price) / (old_qty + qty))
            position["qty"] = str(old_qty + qty)
        else:
            if decimal_value(position["available_qty"]) < qty:
                raise BrokerRejected("insufficient mock position")
            self.data["cash"] = str(cash + qty * price)
            position["qty"] = str(old_qty - qty)
        position["available_qty"] = position["qty"]
        self.data["positions"][sid] = position
        order = {"order_id": "mock-" + command_id, "status": 4, "symbol": symbol, "qty": str(qty), "cum_qty": str(qty), "avg_fill_price": str(price), "text": "bgw:" + command_id}
        self.data["orders"].append(order)
        secure_write(self.path, self.data)
        return {"status": "filled", "order_id": order["order_id"], "filled_qty": str(qty), "avg_fill_price": str(price)}

    async def cancel_order(self, policy: dict, order_id: str, before_submit=None) -> dict:
        raise BrokerRejected("mock orders fill immediately and cannot be cancelled")

    async def close(self) -> None:
        return
