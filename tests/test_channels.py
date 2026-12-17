"""Channel selection and local execution boundaries, without broker connections."""
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from broker_gateway.cli import approve_account, build_parser, make_broker, run_command
from broker_gateway.config import Settings, account_reference, utc_now
from broker_gateway.errors import GatewayError
from broker_gateway.execution import ExecutionEngine
from broker_gateway.store import Store


async def test_channel_inventory(tmp_path, capsys, monkeypatch):
    for key in ("XTP_SDK_DIR", "EMT_SDK_DIR", "EMQUANT_INSTALLER", "MIAOXIANG_SKILL_ZIP"):
        monkeypatch.delenv(key, raising=False)
    state = tmp_path / "unused"
    parser = build_parser()
    await run_command(parser.parse_args(["--state-dir", str(state), "channels"]))
    results = {item["broker"]: item for item in json.loads(capsys.readouterr().out)}
    assert all(item["account_checked"] is False for item in results.values())
    assert {key for key, item in results.items() if item["mode"] == "read_only"} == {"tiger", "gmtrade"}
    assert results["futu"]["mode"] == "simulation"
    assert results["mock"]["mode"] == "local_test"
    for key, item in results.items():
        if item["mode"] == "diagnostics":
            assert item["blockers"]
            with pytest.raises(SystemExit):
                parser.parse_args(["init", "--broker", key])
    assert not state.exists()


@pytest.mark.parametrize("name", ["tiger", "gmtrade"])
async def test_read_only_isolation(tmp_path, name, monkeypatch):
    parser = build_parser()
    await run_command(parser.parse_args(["--state-dir", str(tmp_path), "init", "--broker", name]))
    settings = Settings(tmp_path)
    broker = make_broker(settings)
    assert broker.name == name
    ref = account_reference(name, "paper-test")
    identity = dict(broker=name, broker_account_id="paper-test", account_ref=ref, market="CN", environment="SIMULATE")
    monkeypatch.setattr(broker, "list_accounts", AsyncMock(return_value=[identity]))
    monkeypatch.setattr(broker, "place_order", AsyncMock())
    monkeypatch.setattr(broker, "cancel_order", AsyncMock())
    selected = await approve_account(settings, parser.parse_args(["select-account", "--account", ref]), broker)
    assert selected["execution_enabled"] is False and selected["allowed_run_id"] is None
    args = parser.parse_args(["authorize", "--account", ref, "--symbols", "SZ.000001", "--run", "one", "--enable-trading"])
    with pytest.raises(GatewayError, match="只读"):
        await approve_account(settings, args, broker)
    broker.list_accounts.assert_awaited_once()

    engine = ExecutionEngine(settings, Store(tmp_path / "ledger.db"), broker)
    engine.enable()
    data = dict(identity, cash="5000", positions=[], orders=[], as_of=utc_now())
    monkeypatch.setattr(broker, "snapshot", AsyncMock(return_value=data))
    snapshot = await engine.snapshot(ref)
    assert snapshot["status"] == "paused" and snapshot["policy"] == {"execution_enabled": False}
    broker.snapshot.return_value = dict(data, broker_account_id="other")
    with pytest.raises(GatewayError, match="mismatch"):
        await engine.snapshot(ref)
    assert engine.store.last_seq() == 1

    settings.set_policy(ref, dict(settings.policy(ref), execution_enabled=True, allowed_run_id="one"))
    with pytest.raises(GatewayError, match="read-only"):
        await engine.snapshot(ref)
    for operation in ("place_order", "cancel_order"):
        command = dict(command_id=operation, operation=operation, run_id="one", binding_epoch=1,
                       account_ref=ref, expires_at=(datetime.now(timezone.utc) + timedelta(seconds=45)).isoformat(),
                       payload={"symbol": "SZ.000001", "side": "BUY", "quantity": "100", "limit_price": "10"})
        result = await engine.handle(command)
        assert result["status"] == "rejected" and "read-only" in result["error"]
    broker.place_order.assert_not_awaited()
    broker.cancel_order.assert_not_awaited()
    await broker.close()
