"""Offline, synthetic Tiger order snapshots. Never connect to a broker."""
from types import SimpleNamespace as Row
from unittest.mock import Mock

import pytest

from broker_gateway.adapters.tiger_orders import check_order_page, paper_orders
from broker_gateway.errors import GatewayError

ACCOUNT = "20000000000000001"
SINCE = "2026-01-01T00:00:00.456789Z"
SCOPE = {"account": ACCOUNT, "market": "CN", "sec_type": "STK"}


def order(**fields):
    contract = Row(market="CN", symbol="600000", sec_type="STK", currency="CNH")
    values = dict(account=ACCOUNT, contract=contract, id=101, action="BUY", order_type="LMT",
                  quantity=200, quantity_scale=0, filled=0, filled_scale=0,
                  status=Row(name="HELD"), limit_price=10, avg_fill_price=0, user_mark="bgw:cmd-1")
    return Row(**{**values, **fields})


def test_history_and_working_orders():
    client = Mock()
    partial = order(id=102, status=Row(name="PENDING_CANCEL"), filled=20, avg_fill_price=9.8,
                    user_mark="private note")
    client.get_open_orders.return_value = [order(), partial]
    client.get_orders.side_effect = [
        Row(result=[order(limit_price=10.0),
                    order(id=103, status=Row(name="FILLED"), filled=200,
                          avg_fill_price=9.9, user_mark="bgw:cmd-3")], next_page_token="next"),
        Row(result=[order(id=104, status=Row(name="REJECTED"), user_mark=None),
                    order(id=105, status=Row(name="CANCELLED"), user_mark="")], next_page_token=None),
    ]
    current = paper_orders(client, ACCOUNT, None)
    client.get_orders.assert_not_called()
    assert [item["status"] for item in current] == [2, 3]
    assert "text" not in current[1]
    reports = paper_orders(client, ACCOUNT, SINCE)
    client.get_open_orders.assert_called_with(**SCOPE)
    first, second = [call.kwargs for call in client.get_orders.call_args_list]
    assert first == dict(SCOPE, start_time=1767225600456, end_time=first["end_time"], limit=300, page_token="")
    assert first["end_time"] > first["start_time"] and second == dict(first, page_token="next")
    assert reports[:2] == current
    assert [(row["order_id"], row["status"]) for row in reports[2:]] == [("103", 4), ("104", 6), ("105", 5)]
    assert reports[2]["text"] == "bgw:cmd-3" and reports[2]["cum_qty"] == "200"


@pytest.mark.parametrize("data", [
    {}, {"items": [None]}, {"items": [], "nextPageToken": "next"},
    {"items": [{"status": "Unknown", "totalQuantity": 1, "filledQuantity": 0}]},
    {"items": [{"status": "Submitted", "totalQuantity": 1, "filledQuantity": 1}]},
    {"items": [{"status": "Cancelled", "totalQuantity": 1, "filledQuantity": 1}]},
    {"items": [{"status": "Cancelled", "cancelStatus": "FAILED", "totalQuantity": 2, "filledQuantity": 1}]},
    {"items": [{"status": "PartiallyFilled", "totalQuantity": 2, "filledQuantity": 0}]},
    {"items": [{"status": "Filled", "totalQuantity": 2, "filledQuantity": 1}]},
    {"items": [{"status": "Inactive", "totalQuantity": 2, "filledQuantity": 1}]},
    {"items": [{"status": "Invalid", "totalQuantity": 2, "filledQuantity": 0}]},
    {"items": [{"status": "Submitted", "totalQuantity": 2}]},
])
def test_invalid_order_page(data):
    with pytest.raises(GatewayError):
        check_order_page("orders", data)


@pytest.mark.parametrize("case", [
    "missing", "stalled", "conflict", "same-marker", "bad-marker", "unpriced", "scope", "invalid",
    "cancelled-active", "naive-time",
])
def test_uncertain_history(case):
    client = Mock()
    client.get_open_orders.return_value = [order()]
    history = {
        "conflict": order(status=Row(name="CANCELLED")),
        "same-marker": order(id=999),
        "bad-marker": order(user_mark="bgw:"),
        "unpriced": order(status=Row(name="CANCELLED"), filled=100),
        "scope": order(account="other"),
        "invalid": order(status=Row(name="EXPIRED")),
    }
    if case == "cancelled-active":
        client.get_open_orders.return_value = [order(status=Row(name="CANCELLED"))]
    page = Row(result=[history.get(case, order())], next_page_token="stuck" if case == "stalled" else None)
    client.get_orders.return_value = None if case == "missing" else page
    with pytest.raises(GatewayError):
        paper_orders(client, ACCOUNT, SINCE[:-1] if case == "naive-time" else SINCE)


def test_sdk_order_pages(monkeypatch):
    pytest.importorskip("tigeropen")
    from tigeropen.trade.trade_client import TradeClient

    monkeypatch.setattr("socket.socket.connect", Mock(side_effect=AssertionError("no network")))
    client = object.__new__(TradeClient)
    client._account, client._secret_key, client._lang, client._timezone = ACCOUNT, None, "zh_CN", "Asia/Shanghai"
    fields = dict(account=ACCOUNT, market="CN", symbol="600000", secType="STK", currency="CNH",
                  action="SELL", orderType="LMT", totalQuantity=200, filledQuantity=100, limitPrice=10,
                  avgFillPrice=10.1)
    working = dict(fields, id=321, status="Submitted", userMark="not for publication")
    closed = dict(fields, id=123, status="Cancelled", userMark="bgw:partial-123")
    pages = [{"items": [dict(working, status="PartiallyFilled", cancelStatus="RECEIVED")]},
             {"items": [working], "nextPageToken": "more"}, {"items": [closed]}]
    for method, data in zip(("active_orders", "orders", "orders"), pages):
        check_order_page(method, data)
    fetch = Mock(side_effect=[dict(code=0, data=data) for data in pages])
    client._TradeClient__fetch_data = fetch
    active, cancelled = paper_orders(client, ACCOUNT, SINCE)
    assert active["status"] == 3 and "text" not in active
    assert cancelled == dict(order_id="123", symbol="600000", side=2, qty="200", cum_qty="100",
                             price="10", avg_fill_price="10.1", status=7, text="bgw:partial-123")
    requests = [call.args[0] for call in fetch.call_args_list]
    assert [req._method for req in requests] == ["active_orders", "orders", "orders"]
    assert all(req.biz_model.account == ACCOUNT for req in requests)
    assert requests[-1].biz_model.to_openapi_dict()["page_token"] == "more"
