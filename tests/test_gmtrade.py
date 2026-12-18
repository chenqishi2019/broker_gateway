"""Offline contracts for the pinned MyQuant paper SDK boundary."""
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as Record
from unittest.mock import AsyncMock, Mock

import pytest

from broker_gateway.adapters import gmtrade as gm
from broker_gateway.adapters import gmtrade_probe as probe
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


@pytest.fixture
def activity_sdk(sdk):
    now = datetime.now(gm._SHANGHAI)
    stamp = Record(nanos=0, ToDatetime=Mock(return_value=now), ToJsonString=Mock(return_value=gm.utc_now()))
    base = sdk.Orders.FromString.return_value.data[0]
    sdk.Orders.FromString.return_value.data = [
        Record(**dict(vars(base), created_at=stamp, cl_ord_id=key, status=status, filled_volume=qty))
        for key, status, qty in (
            ("filled", 3, 200), ("cancelled", 5, 0), ("partial", 5, 100), ("expired", 12, 0),
            ("rejected", 8, 0), ("cancelling", 6, 100),
        )
    ]
    sdk.ExecRpts.FromString.return_value.data = [
        Record(account_id="A", cl_ord_id=key, exec_id=str(index), symbol=base.symbol, side=1,
               price=9, volume=100, created_at=stamp, exec_type=15, account_name="private")
        for index, key in enumerate(("filled", "filled", "partial", "cancelling"))
    ] + [Record(account_id="A", exec_type=kind) for kind in (5, 6, 8, 12, 19)]
    sdk.py_gmi_get_execution_reports.return_value = (0, b"synthetic")
    return sdk


async def test_day_activity(activity_sdk, monkeypatch):
    sdk = activity_sdk
    data = gm._query(sdk, "A", "fake-only", activity=True)
    assert set(data) == {"orders", "fills", "as_of"}
    assert [(o["order_id"], o["broker_status"], o["status"], o["cum_qty"]) for o in data["orders"]] == [
        ("filled", 3, 4, "200"), ("cancelled", 5, 5, "0"), ("partial", 5, 7, "100"),
        ("expired", 12, 5, "0"), ("rejected", 8, 6, "0"), ("cancelling", 6, 3, "100"),
    ]
    assert [f["order_id"] for f in data["fills"]] == ["filled", "filled", "partial", "cancelling"]
    assert all(f["qty"] == "100" and f["price"] == "9" and f["created_at"] for f in data["fills"])
    assert not any(key in json.dumps(data) for key in ("account_id", "private", "fake-only"))
    sdk.GetExecrptsReq.assert_called_once_with(account_id="A")
    sdk.py_gmi_place_order.assert_not_called()
    sdk.py_gmi_cancel_order.assert_not_called()
    snapshot = gm._query(sdk, "A", "fake-only")
    assert "fills" not in snapshot and "broker_status" not in snapshot["orders"][0]
    sdk.py_gmi_get_execution_reports.assert_called_once()
    monkeypatch.setenv("GMTRADE_SIM_ACCOUNT_ID", "A")
    monkeypatch.setenv("GMTRADE_SIM_TOKEN", "fake-only")
    adapter = gm.GmtradeBroker(None)
    reader = AsyncMock(return_value=data)
    monkeypatch.setattr(adapter, "_read", reader)
    assert await adapter.day_activity(adapter.account) == data
    with pytest.raises(AuthenticationRequired):
        await adapter.day_activity(dict(adapter.account, broker_account_id="B"))
    with pytest.raises(GatewayError):
        await adapter.day_activity(adapter.account, "2020-01-01T00:00:00+00:00")
    reader.assert_awaited_once_with(activity=True)


@pytest.mark.parametrize("fault", [
    "account_id", "symbol", "side", "price", "volume", "exec_id", "exec_type", "cl_ord_id",
    "duplicate", "missing", "unavailable", "stale_order", "stale_fill",
])
def test_activity_invalid(activity_sdk, fault):
    sdk = activity_sdk
    reports = sdk.ExecRpts.FromString.return_value.data
    if fault == "duplicate":
        reports.append(reports[0])
    elif fault == "missing":
        reports.pop(0)
    elif fault == "unavailable":
        sdk.py_gmi_get_execution_reports.return_value = (1, b"")
    elif fault in ("stale_order", "stale_fill"):
        row = reports[0] if fault == "stale_fill" else sdk.Orders.FromString.return_value.data[0]
        row.created_at = Record(nanos=0, ToDatetime=Mock(
            return_value=datetime.now(gm._SHANGHAI) - timedelta(days=1)))
    else:
        setattr(reports[0], fault, {"account_id": "B", "symbol": "SZSE.000001", "side": 2, "price": 11,
                                    "volume": 90, "exec_id": " ", "exec_type": 16, "cl_ord_id": "other"}[fault])
    with pytest.raises(GatewayError):
        gm._query(sdk, "A", "fake-only", activity=True)


@pytest.mark.parametrize("outcome, status", [
    (probe._OK, "ok"), (probe._NO_FILTER, "isolation_error"), (probe._INVALID, "invalid_sdk"),
    (0, "load_failed"), (-11, "load_failed"), (subprocess.TimeoutExpired("private", 10), "timeout"),
])
def test_preflight(monkeypatch, outcome, status):
    monkeypatch.setenv("GMTRADE_SIM_TOKEN", "private")
    monkeypatch.setattr(probe, "sys", Record(platform="linux", implementation=Record(name="cpython"),
                                            version_info=(3, 10), executable=sys.executable))
    monkeypatch.setattr(probe.platform, "machine", Mock(return_value="x86_64"))
    monkeypatch.setattr(probe.platform, "libc_ver", Mock(return_value=("glibc", "2.36")))
    monkeypatch.setattr(probe, "version", {"gmtrade": "3.0.6", "protobuf": "3.20.3"}.__getitem__)
    run = Mock(return_value=Record(returncode=outcome, stderr=b"private"),
               side_effect=outcome if isinstance(outcome, Exception) else None)
    monkeypatch.setattr(probe.subprocess, "run", run)
    report = gm.gmtrade_preflight()
    assert report["native_status"] == status and not report["account_checked"]
    assert bool(report["blockers"]) == (status != "ok")
    assert "private" not in json.dumps(report) and "private" not in str(run.call_args)
    args, kwargs = run.call_args
    assert args[0] == [sys.executable, "-I", "-m", probe.__name__]
    assert kwargs["env"] == {} and kwargs["timeout"] == 10
    assert all(kwargs[stream] == subprocess.DEVNULL for stream in ("stdin", "stdout", "stderr"))


def test_preflight_blocked(monkeypatch):
    monkeypatch.setattr(probe, "sys", Record(platform="darwin", implementation=Record(name="cpython"),
                                            version_info=(3, 12)))
    monkeypatch.setattr(probe, "version", Mock(side_effect=[probe.PackageNotFoundError("gmtrade"), "4.0.0"]))
    run = Mock()
    monkeypatch.setattr(probe.subprocess, "run", run)
    report = gm.gmtrade_preflight()
    run.assert_not_called()
    assert report["sdk_version"] is None and report["native_status"] == "skipped"
    assert not any(report[k] for k in ("platform_ok", "python_ok", "protobuf_ok", "account_checked"))
    assert report["blockers"]


def test_native_probe(monkeypatch):
    trade = Mock()
    trade.get_version.return_value = "3.0.6"
    trade.gmi_get_c_version.return_value = "native"
    for request in (trade.GetCashReq, trade.GetPositionsReq, trade.GetOrdersReq, trade.GetExecrptsReq):
        request.FromString.return_value.account_id = "offline"
    for response in (trade.Cashes, trade.Positions, trade.Orders, trade.ExecRpts):
        response.FromString.return_value.data = []
    monkeypatch.setitem(sys.modules, "gmtrade.api", Record(trade=trade))
    extension = Record(__loader__=None)
    monkeypatch.setitem(sys.modules, "gmtrade.csdk", Record(c_sdk=extension))
    monkeypatch.setattr(probe, "version", {"gmtrade": "3.0.6", "protobuf": "3.20.3"}.__getitem__)
    network = Mock(side_effect=OSError())
    monkeypatch.setattr(probe, "_deny_network", network)
    assert probe._probe() == probe._NO_FILTER
    trade.get_version.assert_not_called()
    network.side_effect = None
    assert probe._probe() == probe._INVALID
    extension.__loader__ = probe.ExtensionFileLoader("gmtrade.csdk.c_sdk", "synthetic.so")
    assert probe._probe() == probe._OK
    trade.GetExecrptsReq.FromString.return_value.account_id = "wrong"
    assert probe._probe() == probe._INVALID
    for function in (trade.set_endpoint, trade.set_token, trade.py_gmi_login, trade.py_gmi_get_cash,
                     trade.py_gmi_get_execution_reports, trade.py_gmi_place_order, trade.py_gmi_cancel_order):
        function.assert_not_called()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux seccomp only")
def test_linux_network_filter():
    import ctypes.util

    if not ctypes.util.find_library("seccomp"):
        pytest.skip("libseccomp unavailable")
    program = """
import errno, socket
from broker_gateway.adapters.gmtrade_probe import _deny_network
_deny_network()
try:
    socket.socket()
except PermissionError as error:
    assert error.errno == errno.EPERM
else:
    raise AssertionError("network not blocked")
"""
    subprocess.run([sys.executable, "-c", program], check=True, timeout=5,
                   env={"PYTHONPATH": str(Path(gm.__file__).parents[2])})
