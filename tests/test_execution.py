import json
import time
from datetime import datetime, timedelta, timezone

import pytest

from broker_gateway.adapters.mock import MockBroker
from broker_gateway.config import Settings, account_reference
from broker_gateway.errors import GatewayError, UnknownOrder
from broker_gateway.execution import ExecutionEngine
from broker_gateway.store import Store


@pytest.fixture
async def local_engine(tmp_path):
    settings = Settings(tmp_path)
    settings.data["broker"] = "mock"
    settings.save()
    ref = account_reference("mock", "mock-cn")
    policy = {"account_ref": ref, "broker_account_id": "mock-cn", "broker": "mock", "environment": "SIMULATE", "market": "CN", "allowed_run_id": "run-1", "execution_enabled": True, "binding_epoch": 1, "allowed_symbols": ["SZ.000001"], "lot_size": 100, "tick_size": "0.01", "max_order_notional": "10000", "max_daily_notional": "1500", "max_position_notional": "50000"}
    settings.set_policy(ref, policy)
    store = Store(tmp_path / "ledger.db")
    engine = ExecutionEngine(settings, store, MockBroker(settings))
    engine.enable()
    await engine.snapshot(ref)
    return engine, ref


def order(ref, **overrides):
    result = {"type": "command", "command_id": "cmd-1", "run_id": "run-1", "account_ref": ref, "binding_epoch": 1, "expires_at": (datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat(), "operation": "place_order", "payload": {"symbol": "000001.XSHE", "side": "BUY", "quantity": "100", "limit_price": "10"}}
    result.update(overrides)
    return result


async def test_idempotent_fill_survives_restart(local_engine):
    engine, ref = local_engine
    command = order(ref)
    first = await engine.handle(command)
    assert first["status"] == "filled"
    second_engine = ExecutionEngine(engine.settings, engine.store, MockBroker(engine.settings))
    assert await second_engine.handle(command) == first
    assert len(await second_engine.broker.list_orders({})) == 1
    assert engine.store.get_command("cmd-1")["state"] == "filled"


async def test_conflicting_command_rejected(local_engine):
    engine, ref = local_engine
    command = order(ref)
    await engine.handle(command)
    command["payload"]["quantity"] = "200"
    with pytest.raises(GatewayError, match="different content"):
        await engine.handle(command)
    assert len(engine.broker.data["orders"]) == 1


@pytest.mark.parametrize("mode", ["pause", "expiry", "wrong_run", "wrong_epoch", "real"])
async def test_local_pause_expiry_and_cross_run_rejected(local_engine, mode):
    engine, ref = local_engine
    command = order(ref)
    policy = engine.settings.policy(ref)
    if mode == "pause":
        policy["execution_enabled"] = False
    elif mode == "expiry":
        command["expires_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    elif mode == "wrong_run":
        command["run_id"] = "other-run"
    elif mode == "wrong_epoch":
        command["binding_epoch"] = 2
    else:
        policy["environment"] = "REAL"
    engine.settings.set_policy(ref, policy)
    result = await engine.handle(command)
    assert result["status"] in ("rejected", "expired")
    assert not engine.broker.data["orders"]


async def test_daily_limit_counts_filled_and_unknown(local_engine):
    engine, ref = local_engine
    assert (await engine.handle(order(ref)))["status"] == "filled"
    result = await engine.handle(order(ref, command_id="cmd-2"))
    assert result["status"] == "rejected"
    assert "daily" in result["error"]
    assert len(engine.broker.data["orders"]) == 1


async def test_connection_loss_closes_submission_gate(local_engine):
    engine, ref = local_engine
    engine.last_ack = time.monotonic() - 61
    result = await engine.handle(order(ref))
    assert result["status"] == "rejected"
    assert not engine.connected
    assert not engine.broker.data["orders"]


class LossyBroker(MockBroker):
    async def place_order(self, policy, payload, command_id, before_submit=None):
        await super().place_order(policy, payload, command_id, before_submit)
        raise UnknownOrder("response lost")


async def test_unknown_never_resubmits_and_reconciles(local_engine):
    engine, ref = local_engine
    engine.broker = LossyBroker(engine.settings)
    command = order(ref)
    assert (await engine.handle(command))["status"] == "unknown"
    assert (await engine.handle(command))["status"] == "unknown"
    assert len(engine.broker.data["orders"]) == 1
    await engine.snapshot(ref)
    assert engine.store.get_command("cmd-1")["state"] == "filled"
    results = [r["payload"] for r in engine.store.pending_events() if r["event_type"] == "command_result"]
    assert results[-1]["result"]["filled_qty"] == "100"
    assert results[-1]["result"]["cumulative_fills_only"]


class PausingBroker(MockBroker):
    async def place_order(self, policy, payload, command_id, before_submit=None):
        self.settings.set_policy(policy["account_ref"], dict(policy, execution_enabled=False))
        return await super().place_order(policy, payload, command_id, before_submit)


async def test_pause_during_async_preflight_blocks_actual_submit(local_engine):
    engine, ref = local_engine
    engine.broker = PausingBroker(engine.settings)
    engine.broker.settings = engine.settings
    result = await engine.handle(order(ref))
    assert result["status"] == "rejected"
    assert not engine.broker.data["orders"]


async def test_store_interrupted_submission_recovers_unknown(local_engine):
    engine, ref = local_engine
    command = order(ref)
    engine.store.begin_command(command, "1000", "2026-12-12")
    engine.store.recover()
    assert engine.store.get_command("cmd-1")["state"] == "unknown"
    assert (await engine.handle(command))["status"] == "unknown"
    assert not engine.broker.data["orders"]


async def test_only_selected_accounts_are_uploaded(local_engine):
    engine, ref = local_engine
    engine.settings.set_policy(ref, dict(engine.settings.policy(ref), allowed_run_id=None, execution_enabled=False))
    snapshot = await engine.snapshot(ref)
    assert snapshot["allowed_run_id"] is None
    assert snapshot["status"] == "paused"
    with pytest.raises(GatewayError):
        await engine.snapshot("unselected-account")


async def test_pause_command_persists_without_cancelling_orders(local_engine):
    engine, ref = local_engine
    result = await engine.handle(order(ref, operation="pause_new_orders", payload={}))
    assert result["status"] == "accepted"
    assert not engine.settings.policy(ref)["execution_enabled"]
    assert engine.store.get_command("cmd-1")["state"] == "completed"
    assert (await engine.handle(order(ref, command_id="cmd-2")))["status"] == "rejected"


async def test_partial_cancel_reconciles_cumulative_fill(local_engine):
    engine, ref = local_engine
    place = order(ref)
    engine.store.begin_command(place)
    engine.store.finish_command("cmd-1", {"command_id": "cmd-1", "status": "accepted", "order_id": "broker-1"})
    cancel = order(ref, command_id="cancel-1", operation="cancel_order", payload={"client_order_id": "cmd-1"})
    engine.store.begin_command(cancel)
    engine.store.recover()
    await engine.reconcile(ref, [{"order_id": "broker-1", "status": 7, "qty": "100", "cum_qty": "40", "avg_fill_price": "10.05"}])
    for command_id in ("cmd-1", "cancel-1"):
        row = engine.store.get_command(command_id)
        assert row["state"] == "cancelled"
        result = json.loads(row["result_json"])
        assert result["result"]["filled_qty"] == "40"
        assert result["result"]["partial"]


async def test_read_interruption_does_not_block_account(local_engine):
    engine, ref = local_engine
    engine.store.begin_command(order(ref, operation="list_orders", payload={}))
    engine.store.recover()
    assert engine.store.get_command("cmd-1")["state"] == "rejected"
    assert (await engine.handle(order(ref, command_id="cmd-2")))["status"] == "filled"


async def test_first_authorize_increments_binding_epoch(local_engine):
    from broker_gateway.cli import approve_account, build_parser
    engine, ref = local_engine
    policy = engine.settings.policy(ref)
    engine.settings.set_policy(ref, dict(policy, allowed_run_id=None, binding_epoch=1, execution_enabled=False))
    args = build_parser().parse_args(["authorize", "--account", "mock-cn", "--run", "run-1", "--symbols", "SZ.000001", "--enable-trading"])
    await approve_account(engine.settings, args, engine.broker)
    assert engine.settings.policy(ref)["binding_epoch"] == 2
    await approve_account(engine.settings, args, engine.broker)
    assert engine.settings.policy(ref)["binding_epoch"] == 2


async def test_terminal_event_follows_updated_snapshot(local_engine):
    engine, ref = local_engine
    await engine.handle(order(ref))
    events = engine.store.pending_events(limit=100)
    filled = [i for i, row in enumerate(events) if row["event_type"] == "command_result" and row["payload"]["status"] == "filled"]
    assert filled
    prior = [row for row in events[:filled[0]] if row["event_type"] == "account_snapshot"][-1]
    assert prior["payload"]["cash"] == "999000"
    assert prior["payload"]["positions"][0]["qty"] == "100"


async def test_read_aliases_are_scoped_and_do_not_block_orders(local_engine):
    engine, ref = local_engine
    for i, name in enumerate(("sync_account", "get_account_snapshot", "list_orders")):
        command = order(ref, command_id=f"query-{i}", operation=name, payload={})
        assert (await engine.handle(command))["status"] == "accepted"
        assert engine.store.get_command(command["command_id"])["state"] == "completed"
    assert (await engine.handle(order(ref)))["status"] == "filled"
    result = await engine.handle(order(ref, command_id="query-order", operation="get_order", payload={"client_order_id": "cmd-1"}))
    assert result["result"]["status"] == "filled"


class CancelableBroker(MockBroker):
    async def cancel_order(self, policy, order_id, before_submit=None):
        if getattr(self, "change_before_cancel", None):
            self.settings.set_policy(policy["account_ref"], dict(policy, **self.change_before_cancel))
        if before_submit:
            before_submit()
        self.cancelled_id = order_id
        return {"status": "accepted", "order_id": order_id, "cancel_requested": True}


@pytest.mark.parametrize("mode", ["paused", "expired", "unsynchronized", "unknown"])
async def test_cancel_remains_available_when_new_orders_are_disabled(local_engine, mode):
    engine, ref = local_engine
    engine.broker = CancelableBroker(engine.settings)
    policy = engine.settings.policy(ref)
    if mode == "paused":
        policy["execution_enabled"] = False
    elif mode == "expired":
        policy["authorization_expires_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    else:
        engine.synced.discard(ref)
    engine.settings.set_policy(ref, policy)
    assert (await engine.handle(order(ref, command_id="blocked-new")))["status"] == "rejected"
    engine.store.begin_command(order(ref))
    engine.store.finish_command("cmd-1", {"command_id": "cmd-1", "status": "unknown" if mode == "unknown" else "accepted", "order_id": "known-broker-order"})
    cancel = order(ref, command_id="cancel-known", operation="cancel_order", payload={"client_order_id": "cmd-1"})
    assert (await engine.handle(cancel))["status"] == "accepted"
    assert engine.broker.cancelled_id == "known-broker-order"
    for i, override in enumerate(({"run_id": "another-run"}, {"binding_epoch": 2}, {"account_ref": "another-account"})):
        assert (await engine.handle(dict(cancel, command_id=f"unauthorized-{i}", **override)))["status"] == "rejected"


async def test_cancel_rechecks_binding_and_connection(local_engine):
    engine, ref = local_engine
    engine.broker = CancelableBroker(engine.settings)
    engine.broker.settings = engine.settings
    engine.store.begin_command(order(ref))
    engine.store.finish_command("cmd-1", {"command_id": "cmd-1", "status": "accepted", "order_id": "known-order"})
    cancel = order(ref, command_id="cancel-paused-midflight", operation="cancel_order", payload={"client_order_id": "cmd-1"})
    engine.broker.change_before_cancel = {"execution_enabled": False}
    assert (await engine.handle(cancel))["status"] == "accepted"
    engine.broker.cancelled_id = None
    engine.broker.change_before_cancel = {"allowed_run_id": "another-run", "binding_epoch": 2}
    assert (await engine.handle(dict(cancel, command_id="changed-binding")))["status"] == "rejected"
    assert engine.broker.cancelled_id is None
    engine.settings.set_policy(ref, dict(engine.settings.policy(ref), allowed_run_id="run-1", binding_epoch=1))
    engine.disable()
    assert (await engine.handle(dict(cancel, command_id="disconnected-cancel")))["status"] == "rejected"
    assert engine.broker.cancelled_id is None
