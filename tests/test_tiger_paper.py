"""Exercise real SDK serialization with a synthetic broker, never a live account."""
import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from broker_gateway import cli
from broker_gateway.adapters.tiger_submit import Submission
from broker_gateway.config import Settings, account_reference, read_private, secure_write
from broker_gateway.errors import AuthenticationRequired, GatewayError, UnknownOrder
from broker_gateway.execution import ExecutionEngine
from broker_gateway.store import Store

ACCOUNT = "20000000000000001"
REF = account_reference("tiger_paper", ACCOUNT)
LOGIN = {"auth": "oauth2_paper", "paper_account": ACCOUNT}
ORDER = dict(symbol="600000", market="CN", currency="CNH", secType="STK", account=ACCOUNT,
             action="BUY", orderType="LMT", id=5234, totalQuantity=200, filledQuantity=100,
             avgFillPrice=10, limitPrice=10, status="Submitted", userMark="bgw:cmd1")


@pytest.fixture
async def paper(tmp_path, monkeypatch):
    pytest.importorskip("tigeropen")
    from tigeropen.auth.oauth2 import OAuth2Authentication
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("socket.socket.connect", Mock(side_effect=AssertionError("network forbidden")))
    for name in list(os.environ):
        if name.startswith("TIGEROPEN_"):
            monkeypatch.delenv(name)
    monkeypatch.setattr("tigeropen.tiger_open_config.get_mac_address", Mock(return_value="00:00:00:00:00:00"))
    session = Mock()
    session.get_access_token.return_value = "offline-token"
    auth = Mock(return_value=OAuth2Authentication(session))
    monkeypatch.setattr("broker_gateway.tiger_oauth.authentication", auth)
    cash = {"currency": "CNH", "cashBalance": 5000, "cashAvailableForTrade": 5000}
    contract = dict(symbol="600000", market="CN", currency="CNH", secType="STK", lotSize=100,
                    status=1, closeOnly=False, tickSizes=[dict(begin=0, end="Infinity",
                                                              type="CLOSED_OPEN", tickSize=0.01)])
    data = dict(accounts={"items": [{"account": ACCOUNT, "accountType": "PAPER"}]},
                prime_assets={"accountId": ACCOUNT, "segments": [{"category": "S", "currencyAssets": [cash]}]},
                contract={"items": [contract]}, order_no={"orderId": 21}, preview_order={"isPass": True},
                positions={"items": []}, active_orders={"items": []}, orders={"items": []},
                place_order={"id": 5234, "orderId": 21}, cancel_order={"id": 5234})
    calls = []

    def post(url, **kwargs):
        assert url == "https://openapi.tigerfintech.com/gateway"
        assert kwargs["follow_redirects"] is kwargs["trust_env"] is False
        assert kwargs["headers"]["Authorization"] == "Bearer offline-token"
        params = json.loads(kwargs["content"])
        method, body = params["method"], json.loads(params["biz_content"])
        calls.append((method, body))
        assert body.get("account") == (None if method == "accounts" else ACCOUNT)
        if isinstance(data[method], Exception):
            raise data[method]
        if isinstance(data[method], httpx.Response):
            return data[method]
        return httpx.Response(200, json={"code": 0, "data": data[method]})

    monkeypatch.setattr("broker_gateway.adapters.tiger.httpx.post", post)
    parser = cli.build_parser()
    await cli.run_command(parser.parse_args(["--state-dir", str(tmp_path), "init", "--broker", "tiger_paper"]))
    settings = Settings(tmp_path)
    broker = cli.make_broker(settings)
    secure_write(broker.path, LOGIN)
    select = parser.parse_args(["select-account", "--account", REF])
    authorize = parser.parse_args(["authorize", "--account", REF, "--run", "demo", "--symbols",
                                   "SH.600000", "--days", "1", "--enable-trading"])
    cmd = dict(command_id="cmd1", operation="place_order", run_id="demo", account_ref=REF, binding_epoch=2,
               expires_at=(datetime.now(timezone.utc) + timedelta(seconds=45)).isoformat(),
               payload=dict(symbol="600000.XSHG", side="BUY", quantity="200", limit_price="10"))
    return SimpleNamespace(settings=settings, broker=broker, select=select, authorize=authorize, cmd=cmd,
                           data=data, calls=calls, cash=cash, auth=auth, contract=contract)


async def test_login_paper(paper, monkeypatch, capsys):
    p = paper
    p.broker.path.unlink()
    def issue(directory, *, paper_trading):
        assert paper_trading
        store = directory / "tiger-oauth-paper"
        store.mkdir(mode=0o700)
        (store / "check").write_text("candidate")

    login = Mock(side_effect=issue)
    monkeypatch.setattr("broker_gateway.tiger_oauth.login", login)
    monkeypatch.setattr(cli.getpass, "getpass", Mock(return_value=ACCOUNT))
    await cli.login_tiger(p.settings, paper_trading=True)
    login.assert_called_once()
    p.auth.assert_called_once_with(login.call_args.args[0], paper_trading=True)
    assert not login.call_args.args[0].exists()
    assert read_private(p.broker.path) == LOGIN and not p.settings.load()["accounts"]
    marker = p.settings.directory / "tiger-oauth-paper" / "check"
    assert marker.read_text() == "candidate"
    marker.write_text("previous")
    p.data["accounts"]["items"].append({"account": "99999", "accountType": "STANDARD"})
    with pytest.raises(AuthenticationRequired):
        await cli.login_tiger(p.settings, paper_trading=True)
    assert marker.read_text() == "previous" and not login.call_args.args[0].exists()
    assert ACCOUNT not in capsys.readouterr().out


async def test_local_permissions(paper):
    p = paper
    with pytest.raises(GatewayError):
        await cli.login_tiger(p.settings)
    for invalid in (dict(LOGIN, auth="oauth2"), dict(paper_account=ACCOUNT, tiger_id="x", private_key="x")):
        secure_write(p.broker.path, invalid)
        with pytest.raises(AuthenticationRequired):
            await p.broker.list_accounts()
    assert not p.calls
    secure_write(p.broker.path, LOGIN)
    with pytest.raises(GatewayError, match="请先"):
        await cli.approve_account(p.settings, p.authorize, p.broker)
    await cli.approve_account(p.settings, p.select, p.broker)
    p.data["accounts"]["items"].append({"account": "99999", "accountType": "STANDARD"})
    with pytest.raises(AuthenticationRequired):
        await cli.approve_account(p.settings, p.authorize, p.broker)
    assert not p.settings.policy(REF)["execution_enabled"]


async def test_paper_lifecycle(paper):
    p = paper
    await cli.approve_account(p.settings, p.select, p.broker)
    await cli.approve_account(p.settings, p.authorize, p.broker)
    engine = ExecutionEngine(p.settings, Store(p.settings.directory / "ledger.db"), p.broker)
    engine.enable()
    assert (await engine.snapshot(REF))["status"] == "ready"
    answer = await engine.handle(p.cmd)
    assert answer["status"] == "accepted", answer
    assert answer["order_id"] == "5234"
    assert await engine.handle(p.cmd) == answer
    assert [m for m, _ in p.calls[-4:]] == ["contract", "order_no", "preview_order", "place_order"]
    body = p.calls[-1][1]
    assert body["order_id"] == 21 and body["user_mark"] == "bgw:cmd1"
    assert body["order_type"] == "LMT" and body["outside_rth"] is False and body["time_in_force"] == "DAY"
    assert body["total_quantity"] == 200 and body["limit_price"] == 10 and body["action"] == "BUY"
    assert body["symbol"] == "600000" and body["currency"] == "CNH" and body["sec_type"] == "STK"

    p.data["active_orders"]["items"] = p.data["orders"]["items"] = [ORDER]
    p.cash.update(cashBalance=4000, cashAvailableForTrade=3000)
    p.data["positions"]["items"] = [dict(symbol="600000", market="CN", currency="CNH", secType="STK",
                                       account=ACCOUNT, positionQty=100, salableQty=0, averageCost=10, marketValue=1000)]
    assert (await engine.snapshot(REF))["orders"][0]["status"] == 3
    cancel = dict(p.cmd, command_id="cancel", operation="cancel_order", payload={"client_order_id": "cmd1"})
    assert (await engine.handle(cancel))["status"] == "accepted"
    assert p.calls[-1][1]["id"] == 5234
    assert (await engine.snapshot(REF))["frozen_cash"] == "1000"
    assert len(engine.store.commands(REF, True)) == 2
    p.data["active_orders"]["items"] = []
    p.data["orders"]["items"] = [dict(ORDER, status="Cancelled")]
    p.cash.update(cashAvailableForTrade=4000)
    snapshot = await engine.snapshot(REF)
    assert snapshot["frozen_cash"] == "0" and snapshot["positions"][0]["qty"] == "100"
    assert not engine.store.commands(REF, True)
    result = json.loads(engine.store.get_command("cmd1")["result_json"])
    assert result["status"] == "cancelled" and result["result"]["partial"]
    assert result["result"]["filled_qty"] == "100"


@pytest.mark.parametrize("case", ["scope", "mixed", "wrong_market", "lot", "tick", "close_only", "sequence",
                                  "preview", "lease", "lost_cancel", "wrong_id", "transport",
                                  "mismatch", "children", "other_account"])
async def test_fail_closed(paper, case):
    p = paper
    await cli.approve_account(p.settings, p.select, p.broker)
    await cli.approve_account(p.settings, p.authorize, p.broker)
    policy = p.settings.policy(REF)
    guard = Mock()
    if case == "scope":
        policy["execution_enabled"] = False
    if case == "mixed":
        p.data["accounts"]["items"][0]["accountType"] = "STANDARD"
    if case == "wrong_market":
        p.contract["market"] = "HK"
    if case == "lot":
        p.contract["lotSize"] = 500
    if case == "tick":
        p.contract["tickSizes"][0]["tickSize"] = 0.03
    if case == "close_only":
        p.contract["closeOnly"] = True
    if case == "sequence":
        p.data["order_no"] = {"orderId": 0}
    if case == "preview":
        p.data["preview_order"] = {"isPass": 1}
    if case == "lease":
        guard.side_effect = GatewayError("expired")
    if case == "lost_cancel":
        p.data["active_orders"]["items"] = [ORDER]
        p.data["cancel_order"] = {"id": 1234}
    if case == "mismatch":
        p.data["place_order"]["orderId"] = 22
    if case == "children":
        p.data["place_order"]["subIds"] = [5267]
    if case == "other_account":
        p.data["place_order"]["account"] = "99999"
    if case == "wrong_id":
        p.data["place_order"] = {"id": 0}
    if case == "transport":
        p.data["place_order"] = TimeoutError("private")
    sent = case in ("lost_cancel", "wrong_id", "transport", "mismatch", "children", "other_account")
    with pytest.raises(GatewayError) as caught:
        if case == "lost_cancel":
            await p.broker.cancel_order(policy, "5234", guard, original=p.cmd,
                                        previous={"status": "accepted", "order_id": "5234"})
        else:
            await p.broker.place_order(policy, p.cmd["payload"], "cmd1", guard)
    assert isinstance(caught.value, UnknownOrder) == sent
    assert "private" not in str(caught.value)
    assert sum(method in ("place_order", "cancel_order") for method, _ in p.calls) == int(sent)
    assert guard.call_count == int(sent or case == "lease")


@pytest.mark.parametrize("changes", [None, {"userMark": "bgw:other"}, {"action": "SELL"}, {"totalQuantity": 300}])
async def test_cancel_identity(paper, changes):
    p = paper
    await cli.approve_account(p.settings, p.select, p.broker)
    await cli.approve_account(p.settings, p.authorize, p.broker)
    if changes:
        p.data["active_orders"]["items"] = [dict(ORDER, **changes)]
    guard = Mock()
    with pytest.raises(GatewayError):
        await p.broker.cancel_order(p.settings.policy(REF), "5234", guard, original=p.cmd,
                                    previous={"status": "accepted", "order_id": "5234"})
    guard.assert_not_called()
    assert not any(m == "cancel_order" for m, _ in p.calls)


@pytest.mark.parametrize("fields", [{}, {"position": 200, "positionQty": 100}, {"positionScale": 1, "position": 100}])
async def test_missing_position(paper, fields):
    p = paper
    await cli.approve_account(p.settings, p.select, p.broker)
    p.data["positions"]["items"] = [dict(symbol="600000", market="CN", currency="CNH", secType="STK",
                                       account=ACCOUNT, salableQty=0, averageCost=10, marketValue=1000, **fields)]
    with pytest.raises(GatewayError):
        await p.broker.snapshot(p.settings.policy(REF))


@pytest.mark.parametrize("code", [1000, 1010, 4000, 1300])
async def test_business_error(paper, code):
    p = paper
    await cli.approve_account(p.settings, p.select, p.broker)
    await cli.approve_account(p.settings, p.authorize, p.broker)
    p.data["place_order"] = httpx.Response(200, json={"code": code})
    with pytest.raises(GatewayError) as caught:
        await p.broker.place_order(p.settings.policy(REF), p.cmd["payload"], "cmd1", Mock())
    assert isinstance(caught.value, UnknownOrder) == (code == 1300)
    assert sum(method == "place_order" for method, _ in p.calls) == 1


async def test_sell_capacity(paper):
    p = paper
    await cli.approve_account(p.settings, p.select, p.broker)
    await cli.approve_account(p.settings, p.authorize, p.broker)
    p.data["positions"]["items"] = [dict(symbol="600000", market="CN", currency="CNH", secType="STK",
                                       account=ACCOUNT, positionQty=300, salableQty=200, averageCost=10, marketValue=3000)]
    engine = ExecutionEngine(p.settings, Store(p.settings.directory / "ledger.db"), p.broker)
    engine.enable()
    await engine.snapshot(REF)
    p.cmd["payload"]["side"] = "SELL"
    assert (await engine.handle(p.cmd))["status"] == "accepted"
    assert p.calls[-1][1]["action"] == "SELL"
    second = dict(p.cmd, command_id="sell2", payload=dict(p.cmd["payload"], quantity="100"))
    assert (await engine.handle(second))["status"] == "rejected"
    assert sum(method == "place_order" for method, _ in p.calls) == 1
    p.data["orders"]["items"] = [dict(ORDER, action="SELL", status="Cancelled", avgFillPrice=0, filledQuantity=0)]
    assert (await engine.snapshot(REF))["status"] == "ready"
    p.data["order_no"]["orderId"] = 22
    p.data["place_order"] = {"id": 5235, "orderId": 22}
    assert (await engine.handle(dict(second, command_id="sell3")))["status"] == "accepted"


async def test_unknown_recovery(paper):
    p = paper
    await cli.approve_account(p.settings, p.select, p.broker)
    await cli.approve_account(p.settings, p.authorize, p.broker)
    engine = ExecutionEngine(p.settings, Store(p.settings.directory / "ledger.db"), p.broker)
    engine.enable()
    await engine.snapshot(REF)
    p.data["place_order"] = TimeoutError("offline")
    answer = await engine.handle(p.cmd)
    assert answer["status"] == "unknown"
    assert (await engine.snapshot(REF))["status"] == "error"
    assert (await engine.handle(p.cmd))["status"] == "unknown"
    assert sum(method == "place_order" for method, _ in p.calls) == 1
    p.data["orders"]["items"] = [dict(ORDER, status="Cancelled", avgFillPrice=0, filledQuantity=0)]
    assert (await engine.snapshot(REF))["status"] == "ready"
    assert engine.store.get_command("cmd1")["state"] == "cancelled"


async def test_day_activity_cli(tmp_path, monkeypatch, capsys):
    parser = cli.build_parser()
    settings = Settings(tmp_path)
    settings.data["broker"] = "gmtrade"
    ref = account_reference("gmtrade", "example")
    policy = dict(broker="gmtrade", broker_account_id="example", account_ref=ref, environment="SIMULATE",
                  market="CN", allowed_run_id=None, execution_enabled=False)
    settings.data["accounts"] = {ref: policy}
    settings.save()
    broker = cli.make_broker(settings)
    monkeypatch.setattr(cli, "make_broker", Mock(return_value=broker))
    broker.day_activity = AsyncMock(return_value={"orders": [], "fills": []})
    await cli.run_command(parser.parse_args(["--state-dir", str(tmp_path), "day-activity", "--account", ref]))
    broker.day_activity.assert_awaited_once_with(policy)
    assert json.loads(capsys.readouterr().out) == {"orders": [], "fills": []}


def test_submission_guard():
    callback = Mock()
    gate = Submission("place_order", callback)
    with pytest.raises(GatewayError):
        gate.begin("cancel_order")
    gate.begin("place_order")
    with pytest.raises(GatewayError):
        gate.begin("place_order")
    callback.assert_called_once()
