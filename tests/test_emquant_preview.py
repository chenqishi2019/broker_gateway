"""Synthetic gateway commands and Eastmoney scanner reports, in memory only."""
from copy import deepcopy
from decimal import Decimal

import pytest

from broker_gateway.adapters.emquant_preview import preview_cancel, preview_order
from broker_gateway.config import account_reference
from broker_gateway.errors import GatewayError


ACCOUNT = "paper-fixture-01"
SCAN = "offline-scan"


@pytest.fixture
def intents():
    scope = dict(account_ref=account_reference("emquant", ACCOUNT), run_id="offline-demo", binding_epoch=1)
    buy = dict(**scope, operation="place_order", command_id="fixture-1",
               payload=dict(symbol="600000.XSHG", side="BUY", quantity="200", limit_price="10"))
    cancel = dict(**scope, operation="cancel_order", command_id="cancel-1",
                  payload={"client_order_id": "fixture-1"})
    report = dict(account_id=ACCOUNT, scan_name=SCAN, sid="fixture-1", cl_ord_id="client-1",
                  order_id="counter-1", symbol="SHSE.600000", order_type=1, order_business=1,
                  price="10.00", volume="200", status=2, filled_volume="100", filled_vwap="9.9",
                  filled_amount="990")
    return buy, cancel, report


@pytest.mark.parametrize("symbol,side,expected_symbol,expected_business", [
    ("600000.XSHG", "BUY", "SHSE.600000", "1"), ("SZ.000001", "SELL", "SZSE.000001", "2"),
    ("300001.XSHE", "BUY", "SZSE.300001", "1"), ("SH.688001", "SELL", "SHSE.688001", "2"),
])
def test_order_fields(intents, symbol, side, expected_symbol, expected_business):
    buy, _, report = intents
    buy["payload"].update(symbol=symbol, side=side, limit_price="11.80")
    snapshot = {"orders": [dict(report, sid="", scan_name="")]}
    original = deepcopy((buy, snapshot))
    fields = preview_order(ACCOUNT, buy, snapshot)
    assert fields == {"sid": "fixture-1", "account_id": ACCOUNT, "symbol": expected_symbol, "volume": 200,
                      "order_type": "1", "order_business(order_biz)": expected_business,
                      "price": Decimal("11.80"), "comment": ""}
    assert (buy, snapshot) == original


@pytest.mark.parametrize("key,value", [
    ("side", "SHORT"), ("side", 1), ("order_type", "MKT"), ("account_id", "other"),
    ("symbol", "600000"), ("symbol", "SZ.600000"), ("symbol", "SH.510300"), ("symbol", "430047.XBSE"),
    ("symbol", "000001.XSHG"), ("symbol", "SZ.00１２３４"), ("symbol", "SH.600000.XSHE"),
    ("quantity", "1e2"), ("quantity", "100.5"), ("quantity", "0"), ("quantity", "110"),
    ("limit_price", 10.00), ("limit_price", "11.801"), ("limit_price", "NaN"), ("limit_price", "-1"),
])
def test_invalid_intent(intents, key, value):
    buy, _, _ = intents
    buy["payload"][key] = value
    with pytest.raises(GatewayError):
        preview_order(ACCOUNT, buy, {"orders": []})


@pytest.mark.parametrize("key,value", [
    ("account_ref", account_reference("gmtrade", ACCOUNT)), ("run_id", ""), ("binding_epoch", True),
    ("operation", "list_orders"), ("command_id", "bad\nid"), ("command_id", ""), ("payload", None),
])
def test_invalid_scope(intents, key, value):
    buy, cancel, report = intents
    with pytest.raises(GatewayError):
        preview_order(ACCOUNT, dict(buy, **{key: value}), {"orders": []})
    with pytest.raises(GatewayError):
        preview_cancel(ACCOUNT, SCAN, dict(cancel, **{key: value}), buy, {"orders": [report]})


def test_snapshot_scope(intents):
    buy, _, report = intents
    for snapshot in (None, {}, {"orders": None}, {"orders": [{}]}, {"orders": [dict(report, sid=None)]},
                     {"orders": [dict(report, status=5, scan_name="other")]},
                     {"orders": [dict(report, account_id="other", sid="unused")]}):
        with pytest.raises(GatewayError):
            preview_order(ACCOUNT, buy, snapshot)


@pytest.mark.parametrize("status,filled", [(1, "0"), (2, "100")])
def test_cancel_fields(intents, status, filled):
    buy, cancel, report = intents
    report.update(status=status, filled_volume=filled)
    if not int(filled):
        report.update(filled_vwap="0", filled_amount="0")
    snapshot = {"orders": [report]}
    original = deepcopy((buy, cancel, snapshot))
    assert preview_cancel(ACCOUNT, SCAN, cancel, buy, snapshot) == {"sid": "fixture-1", "comment": ""}
    assert (buy, cancel, snapshot) == original


@pytest.mark.parametrize("key,value", [
    ("account_id", "another"), ("scan_name", "other"), ("scan_name", ""), ("sid", ""),
    ("cl_ord_id", ""), ("order_id", "0"), ("status", 3), ("status", 5), ("status", 6), ("status", 8),
    ("status", 10), ("status", 12), ("status", True), ("status", 1), ("filled_volume", "200"),
    ("filled_volume", "0"), ("filled_volume", "100.1"), ("volume", "300"), ("symbol", "SZSE.000001"),
    ("order_type", 2), ("order_business", 2), ("price", "10.01"),
])
def test_cancel_rejected(intents, key, value):
    buy, cancel, report = intents
    report[key] = value
    with pytest.raises(GatewayError) as error:
        preview_cancel(ACCOUNT, SCAN, cancel, buy, {"orders": [report]})
    assert ACCOUNT not in str(error.value)


def test_cancel_ambiguous(intents):
    buy, cancel, report = intents
    other = dict(report, sid="unused", cl_ord_id="client-2", order_id="counter-2")
    for rows in ([], [report, dict(other, sid="fixture-1", scan_name="other")],
                 [report, dict(other, cl_ord_id="client-1")], [report, dict(other, order_id="counter-1")]):
        with pytest.raises(GatewayError):
            preview_cancel(ACCOUNT, SCAN, cancel, buy, {"orders": rows})
    for change in ({"payload": {"client_order_id": "client-1"}}, {"payload": {"client_order_id": "counter-1"}},
                   {"run_id": "other"}, {"binding_epoch": 2}, {"command_id": "fixture-1"}):
        with pytest.raises(GatewayError):
            preview_cancel(ACCOUNT, SCAN, dict(cancel, **change), buy, {"orders": [report]})
