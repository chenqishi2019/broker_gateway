"""Offline contracts for the pinned MyQuant paper SDK boundary."""
import json
import sys
from types import SimpleNamespace as Record
from unittest.mock import AsyncMock, Mock

import pytest

from broker_gateway.adapters import gmtrade as gm
from broker_gateway.errors import AuthenticationRequired, BrokerRejected, GatewayError


@pytest.fixture
def sdk():
    trade = Mock()
    trade.py_gmi_login.return_value = 0
    trade.Cashes.FromString.return_value.data = [
        Record(account_id="A", available=900, order_frozen=100, nav=3200)]
    trade.Positions.FromString.return_value.data = [
        Record(account_id="A", symbol="SZSE.000001", side=1, volume=200, volume_today=50,
               order_frozen=50, available=150, vwap=10, price=11)]
    trade.Orders.FromString.return_value.data = [
        Record(account_id="A", symbol="SHSE.600000", side=1, volume=200, filled_volume=100,
               filled_vwap=9, price=10, cl_ord_id="my-id", status=2, order_type=1)]
    for query in (trade.py_gmi_get_cash, trade.py_gmi_get_positions, trade.py_gmi_get_orders):
        query.return_value = (0, b"synthetic")
    return trade


def test_query(sdk):
    result = gm._query(sdk, "A", "offline")
    sdk.set_endpoint.assert_called_once_with("api.myquant.cn:9000")
    sdk.py_gmi_login.assert_called_once_with("A")
    for request in (sdk.GetCashReq, sdk.GetPositionsReq, sdk.GetOrdersReq):
        assert all(call.kwargs == {"account_id": "A"} for call in request.call_args_list)
    assert (result["cash"], result["cash_balance"], result["frozen_cash"]) == ("900", "1000", "100")
    assert result["positions"] == [dict(symbol="SZ.000001", stock_id="000001.XSHE", qty="200",
                                        avg_cost="10", available_qty="100", market_value="2200")]
    assert result["orders"] == [dict(order_id="my-id", symbol="SH.600000", side=1, qty="200", status=3,
                                     price="10", cum_qty="100", avg_fill_price="9")]
    sdk.py_gmi_get_positions.return_value = (0, b"")
    sdk.Positions.FromString.return_value.data = []
    assert gm._query(sdk, "A", "offline")["positions"] == []


@pytest.mark.parametrize("fault", ["login", "unavailable", "empty", "changed", "other", "future", "fund", "short", "duplicate"])
def test_fail_closed(sdk, fault):
    if fault == "login":
        sdk.py_gmi_login.return_value = 8
    elif fault == "unavailable":
        sdk.py_gmi_get_orders.return_value = (1, b"")
    elif fault == "empty":
        sdk.Cashes.FromString.return_value.data = []
    elif fault == "changed":
        sdk.Cashes.FromString.side_effect = [
            Record(data=[Record(account_id="A", available=i, order_frozen=0, nav=900)]) for i in (900, 800)]
    elif fault == "other":
        sdk.Orders.FromString.return_value.data[0].account_id = "B"
    elif fault == "future":
        sdk.Positions.FromString.return_value.data[0].symbol = "CFFEX.IF2412"
    elif fault == "fund":
        sdk.Positions.FromString.return_value.data[0].symbol = "SHSE.510300"
    elif fault == "short":
        sdk.Positions.FromString.return_value.data[0].side = 2
    elif fault == "duplicate":
        sdk.Orders.FromString.return_value.data *= 2
    with pytest.raises(GatewayError):
        gm._query(sdk, "A", "offline")


@pytest.mark.parametrize("status,filled,expected", [
    (10, 0, 1), (1, 0, 2), (6, 100, 3), (3, 200, 4), (5, 0, 5), (8, 0, 6), (5, 100, 7),
    (12, 100, 7), (99, 0, None), (3, 100, None), (2, 0, None), (8, 100, None)])
def test_order_status(sdk, status, filled, expected):
    row = sdk.Orders.FromString.return_value.data[0]
    row.status, row.filled_volume, row.side = status, filled, 2
    if expected is None:
        with pytest.raises(GatewayError):
            gm._orders([row])
    else:
        order, = gm._orders([row])
        assert (order["side"], order["status"], order["cum_qty"]) == (2, expected, str(filled))


async def test_account_scope(monkeypatch):
    monkeypatch.setenv("GMTRADE_SIM_ACCOUNT_ID", "A,B")
    monkeypatch.setenv("GMTRADE_SIM_TOKEN", "fake-only")
    with pytest.raises(AuthenticationRequired):
        await gm.GmtradeBroker(None).list_accounts()
    monkeypatch.setenv("GMTRADE_SIM_ACCOUNT_ID", "A")
    adapter = gm.GmtradeBroker(None)
    reader = AsyncMock(return_value={"orders": []})
    with monkeypatch.context() as patch:
        patch.setattr(adapter, "_read", reader)
        account, = await adapter.list_accounts()
        assert account["environment"] == "SIMULATE" and account["market"] == "CN"
        assert "fake-only" not in json.dumps(await adapter.snapshot(account))
        assert await adapter.list_orders(account) == []
        reader.reset_mock()
        for invalid in ({"broker_account_id": "B"}, {"account_ref": "other"}, {"broker": "futu"},
                        {"market": "US"}, {"environment": "REAL"}, {"execution_enabled": True}, {"allowed_run_id": "333"}):
            with pytest.raises(AuthenticationRequired):
                await adapter.snapshot(dict(account, **invalid))
        with pytest.raises(GatewayError):
            await adapter.list_orders(account, "2020-01-01T00:00:00+00:00")
        submit = Mock()
        with pytest.raises(BrokerRejected):
            await adapter.place_order(account, {}, "test", submit)
        with pytest.raises(BrokerRejected):
            await adapter.cancel_order(account, "test", submit)
        submit.assert_not_called()
        reader.assert_not_awaited()
    await adapter.close()
    with pytest.raises(AuthenticationRequired):
        await adapter.list_accounts()


async def test_unsupported_host(monkeypatch):
    monkeypatch.setenv("GMTRADE_SIM_ACCOUNT_ID", "A")
    monkeypatch.setenv("GMTRADE_SIM_TOKEN", "fake-only")
    monkeypatch.setattr(gm, "sys", Record(platform="darwin"))
    with pytest.raises(GatewayError, match="Linux x86_64"):
        await gm.GmtradeBroker(None).list_accounts()


async def test_worker_failure(monkeypatch):
    monkeypatch.setenv("GMTRADE_SIM_ACCOUNT_ID", "A")
    monkeypatch.setenv("GMTRADE_SIM_TOKEN", "fake-only")
    monkeypatch.setattr(gm, "sys", Record(platform="linux", implementation=Record(name="cpython"),
                                         version_info=(3, 10), executable=sys.executable))
    monkeypatch.setattr(gm.platform, "machine", Mock(return_value="x86_64"))
    child = Mock(returncode=4, communicate=AsyncMock(return_value=(b"fake-only", None)))
    spawn = AsyncMock(return_value=child)
    monkeypatch.setattr(gm.asyncio, "create_subprocess_exec", spawn)
    adapter = gm.GmtradeBroker(None)
    with pytest.raises(AuthenticationRequired) as exc:
        await adapter.list_accounts()
    assert "fake-only" not in str(exc.value) and "fake-only" not in str(spawn.await_args)
    child.returncode = 1
    with pytest.raises(GatewayError) as exc:
        await adapter.list_accounts()
    assert "fake-only" not in str(exc.value)
