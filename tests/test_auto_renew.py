"""Periodic grant extensions on a synthetic Futu account, without any socket IO."""
import json
import sys
from contextlib import ExitStack
from datetime import datetime, time, timedelta, timezone
from unittest.mock import Mock, patch

import httpx
import pytest

from broker_gateway import cli
from broker_gateway.client import GatewayClient
from broker_gateway.config import Settings, parse_time, read_private, secure_write
from broker_gateway.errors import GatewayError
from broker_gateway.execution import ExecutionEngine
from broker_gateway.store import Store
from test_execution import local_engine, order
from test_futu import simulation_read_response
from test_renewal import renewal


BEIJING = timezone(timedelta(hours=8))


@pytest.fixture
def gateway(renewal, monkeypatch):
    settings, ref, handler = renewal
    monkeypatch.setattr("builtins.input", Mock(side_effect=AssertionError("unexpected prompt")))
    monkeypatch.setattr(sys.stdin, "isatty", Mock(return_value=False))
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    settings.set_policy(ref, dict(settings.policy(ref), authorization_expires_at=expires.isoformat()))
    store = Store(settings.directory / "ledger.db")
    engine = ExecutionEngine(settings, store, cli.make_broker(settings))
    engine.enable()
    return GatewayClient(settings, store, engine), ref, handler, read_private(settings.credentials_path)


async def _configure(settings, *options):
    args = cli.build_parser().parse_args([
        "--state-dir", str(settings.directory), "auto-renew", "--run", "test-run", *options,
    ])
    await cli.run_command(args)


@pytest.mark.parametrize("invalid", [False, True])
async def test_opt_in_during_authorize(gateway, invalid):
    client, ref, handler, session = gateway
    settings, broker = client.settings, client.engine.broker
    secure_write(settings.oauth_path, dict(read_private(settings.oauth_path), scope="trade:read trade:write"))
    previous = settings.policy(ref)
    selected = {key: previous[key] for key in ("account_ref", "broker_account_id", "broker", "environment", "market")}
    settings.set_policy(ref, dict(selected, allowed_run_id=None, execution_enabled=False, binding_epoch=1))
    before = settings.load()
    last_day = datetime.now(BEIJING).date() + timedelta(days=-1 if invalid else 20)
    args = cli.build_parser().parse_args([
        "authorize", "--account", ref, "--run", "test-run", "--symbols", "SZ.000001",
        "--days", "1", "--enable-trading", "--auto-renew", "--until", last_day.isoformat(),
    ])
    if invalid:
        with pytest.raises(GatewayError):
            await cli.approve_account(settings, args, broker)
        assert settings.load() == before
        return

    approved = await cli.approve_account(settings, args, broker)
    assert approved["auto_renew"] and approved["auto_renew_until"] == args.until
    assert ref in settings.load()["auto_renew"]
    grant = settings.policy(ref)
    handler.side_effect = [httpx.Response(403)]
    with pytest.raises(GatewayError):
        await broker.place_order(grant, {"symbol": "SZ.000001", "side": "BUY", "quantity": "100",
                                        "limit_price": "5.00"}, "synthetic")
    assert handler.call_args.args[0].method == "POST"
    handler.reset_mock()
    handler.side_effect = simulation_read_response
    assert (await client.sync_account(ref, session))["status"] == "auth_required"
    assert ref not in settings.load().get("auto_renew", {})
    assert not settings.policy(ref)["execution_enabled"]
    assert settings.policy(ref)["authorization_expires_at"] == grant["authorization_expires_at"]


async def test_automatic_extension(gateway):
    client, ref, handler, session = gateway
    settings, store = client.settings, client.store
    initial = settings.policy(ref)
    day = datetime.now(BEIJING).date().isoformat()
    command = order(ref, run_id="test-run", binding_epoch=initial["binding_epoch"])
    store.begin_command(command, notional="1000", trade_day=day)
    store.finish_command(command["command_id"], {"command_id": command["command_id"], "status": "filled"})

    await _configure(settings, "--enable")
    handler.assert_not_called()
    assert settings.policy(ref) == initial
    rule = settings.load()["auto_renew"][ref]

    snapshot = await client.sync_account(ref, session)
    assert snapshot["status"] == "ready"
    updated = settings.policy(ref)
    expected = parse_time(initial["authorization_expires_at"]) + timedelta(days=7)
    assert parse_time(updated["authorization_expires_at"]) == expected
    assert updated == dict(initial, authorization_expires_at=updated["authorization_expires_at"])
    assert snapshot["policy"]["authorization_expires_at"] == updated["authorization_expires_at"]
    await client.sync_account(ref, session)
    assert settings.policy(ref) == updated
    assert store.daily_reserved(ref, day) == ["1000"]
    assert handler.called
    events = store.pending_events()
    assert events[-1]["payload"]["policy"]["authorization_expires_at"] == updated["authorization_expires_at"]
    for event in events:
        if event["event_type"] == "account_snapshot":
            public = event["payload"]["policy"]
            assert public["auto_renew"] is True and public["auto_renew_until"] is None
    serialized = json.dumps(events)
    for private in (rule["grant"], settings.load()["auto_renew"][ref]["grant"], rule["device"]["gateway_id"],
                    rule["device"]["url"], '"device"', '"owner_id"', '"grant"', "fake-device-token", "fake-token", "fake-refresh"):
        assert private not in serialized


async def test_until_uses_beijing_calendar(gateway):
    client, ref, _, session = gateway
    last_day = datetime.now(BEIJING).date() + timedelta(days=2)
    await _configure(client.settings, "--enable", "--until", last_day.isoformat())
    pending = (await client.engine.snapshot(ref))["policy"]
    assert pending["auto_renew"] is True
    assert parse_time(pending["auto_renew_until"]) == datetime.combine(last_day, time.max, BEIJING)
    final = (await client.sync_account(ref, session))["policy"]
    assert final["auto_renew"] is False and final["auto_renew_until"] is None
    deadline = client.settings.policy(ref)["authorization_expires_at"]
    assert final["authorization_expires_at"] == deadline
    midnight = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=BEIJING)
    assert midnight - timedelta(seconds=1) <= parse_time(deadline) <= midnight
    await client.sync_account(ref, session)
    assert client.settings.policy(ref)["authorization_expires_at"] == deadline


@pytest.mark.parametrize("reason", ["default", "disabled", "local_pause", "remote_pause", "denied",
                                    "disconnected", "device", "new_token", "scope", "unauthorized", "changed_limit",
                                    "edited_scope"])
async def test_no_automatic_extension(gateway, reason):
    client, ref, handler, session = gateway
    settings = client.settings
    original = settings.policy(ref)
    if reason != "default":
        await _configure(settings, "--enable")
    if reason == "disabled":
        await _configure(settings, "--disable")
    elif reason == "local_pause":
        await cli.run_command(cli.build_parser().parse_args(["--state-dir", str(settings.directory), "pause"]))
    elif reason == "remote_pause":
        client.engine.pause_locally({"account_ref": ref, "run_id": "test-run",
                                     "binding_epoch": original["binding_epoch"]})
    elif reason == "denied":
        settings.set_policy(ref, dict(original, futu_write_denied=True, execution_enabled=False))
    elif reason == "disconnected":
        client.engine.disable()
    elif reason == "device":
        device = read_private(settings.credentials_path)
        secure_write(settings.credentials_path, dict(device, gateway_id="different-gateway"))
    elif reason == "new_token":
        secure_write(settings.credentials_path, dict(session, device_token="different-token"))
    elif reason == "scope":
        secure_write(settings.oauth_path, dict(read_private(settings.oauth_path), scope="trade:read trade:write"))
    elif reason == "unauthorized":
        handler.side_effect = [httpx.Response(401)]
    elif reason == "changed_limit":
        settings.set_policy(ref, dict(original, max_order_notional="20000"))
    elif reason == "edited_scope":
        settings.load()["accounts"][ref]["allowed_symbols"].append("SZ.000002")
        settings.save()

    before = settings.policy(ref)
    if reason in ("local_pause", "remote_pause", "denied"):
        assert before["execution_enabled"] is False
    if reason == "unauthorized":
        with pytest.raises(GatewayError):
            await client.sync_account(ref, session)
    elif reason == "disconnected":
        try:
            await client.sync_account(ref, session)
        except GatewayError:
            pass
    else:
        public = (await client.sync_account(ref, session))["policy"]
        if reason not in ("scope", "new_token"):
            assert public["auto_renew"] is False and public["auto_renew_until"] is None
    assert settings.policy(ref) == before


@pytest.mark.parametrize("case", ["wrong_run", "wrong_account", "stale", "invalid_date", "injected"])
async def test_public_renewal_ignores_unverified_fields(gateway, case):
    client, ref, _, _ = gateway
    settings = client.settings
    await _configure(settings, "--enable")
    data = settings.load()
    rule = data["auto_renew"][ref]
    if case == "wrong_run":
        rule["run"] = "different-run"
    elif case == "wrong_account":
        data["accounts"][ref]["account_ref"] = "other-account"
    elif case == "stale":
        data["accounts"][ref]["binding_epoch"] += 1
    elif case == "invalid_date":
        rule["until"] = "private-value"
    elif case == "injected":
        data["accounts"][ref].update(auto_renew=rule, auto_renew_until="private-value")
    settings.save()
    public = (await client.engine.snapshot(ref))["policy"]
    assert public["auto_renew"] is False and public["auto_renew_until"] is None
    serialized = json.dumps(client.store.pending_events())
    assert rule["grant"] not in serialized and "private-value" not in serialized
    assert settings.load() == data


async def test_other_channel_omits_renewal(local_engine):
    engine, ref = local_engine
    policy = engine.settings.policy(ref)
    engine.settings.set_policy(ref, dict(policy, auto_renew=True, auto_renew_until="injected"))
    public = (await engine.snapshot(ref))["policy"]
    assert "auto_renew" not in public and "auto_renew_until" not in public


@pytest.mark.parametrize("case", ["expired", "paused"])
async def test_opt_in_requires_current_grant(renewal, case):
    settings, ref, handler = renewal
    if case == "paused":
        future = datetime.now(timezone.utc) + timedelta(days=1)
        settings.set_policy(ref, dict(settings.policy(ref), execution_enabled=False,
                                      authorization_expires_at=future.isoformat()))
    before = settings.policy(ref)
    with pytest.raises(GatewayError):
        await _configure(settings, "--enable")
    handler.assert_not_called()
    assert ref not in settings.load().get("auto_renew", {})
    assert settings.policy(ref) == before


def _empty_history(request):
    if request.url.path.endswith("/history-orders"):
        assert request.method == "GET"
        return httpx.Response(200, json={"ret_code": 0, "data": {"orders": []}})
    return simulation_read_response(request)


async def test_unknown_order_stays_blocked(gateway):
    client, ref, handler, session = gateway
    await _configure(client.settings, "--enable")
    before = client.settings.policy(ref)
    command = order(ref, run_id="test-run", binding_epoch=before["binding_epoch"])
    client.store.begin_command(command)
    client.store.finish_command(command["command_id"], {"command_id": command["command_id"], "status": "unknown"})
    handler.side_effect = _empty_history
    snapshot = await client.sync_account(ref, session)
    assert snapshot["status"] == "error"
    assert client.store.get_command(command["command_id"])["state"] == "unknown"
    assert client.settings.policy(ref) == before


async def test_reconnect_after_deadline(gateway):
    client, ref, _, session = gateway
    await _configure(client.settings, "--enable")
    client.engine.disable()
    late = parse_time(client.settings.policy(ref)["authorization_expires_at"]) + timedelta(minutes=5)
    with ExitStack() as stack:
        for module in ("auto_renew", "config", "adapters.futu", "execution"):
            clock = stack.enter_context(patch(f"broker_gateway.{module}.datetime", wraps=datetime))
            clock.now.return_value = late
        client.engine.enable()
        snapshot = await client.sync_account(ref, session)
    assert snapshot["status"] == "ready"
    assert parse_time(client.settings.policy(ref)["authorization_expires_at"]) == late + timedelta(days=7)


async def test_periodic_renewal_survives_restart(gateway, capsys):
    client, ref, _, session = gateway
    initial = parse_time(client.settings.policy(ref)["authorization_expires_at"])
    await _configure(client.settings, "--enable")
    with patch("broker_gateway.client.asyncio.sleep", side_effect=StopAsyncIteration):
        with pytest.raises(StopAsyncIteration):
            await client.sync(session)
    settings = Settings(client.settings.directory)
    engine = ExecutionEngine(settings, client.store, client.engine.broker)
    engine.enable()
    restarted = GatewayClient(settings, client.store, engine)
    first = initial + timedelta(days=7)
    assert parse_time(settings.policy(ref)["authorization_expires_at"]) == first
    await restarted.sync_account(ref, session)
    assert parse_time(settings.policy(ref)["authorization_expires_at"]) == first
    with ExitStack() as stack:
        for module in ("auto_renew", "config", "adapters.futu", "execution"):
            clock = stack.enter_context(patch(f"broker_gateway.{module}.datetime", wraps=datetime))
            clock.now.return_value = first - timedelta(hours=2)
        await restarted.sync_account(ref, session)
    second = first + timedelta(days=7)
    assert parse_time(settings.policy(ref)["authorization_expires_at"]) == second
    args = cli.build_parser().parse_args(["--state-dir", str(settings.directory), "status"])
    capsys.readouterr()
    await cli.run_command(args)
    assert json.loads(capsys.readouterr().out)["accounts"][0]["auto_renew"] is True
    await _configure(settings, "--disable")
    assert parse_time(settings.policy(ref)["authorization_expires_at"]) == second
    assert ref not in settings.load().get("auto_renew", {})
