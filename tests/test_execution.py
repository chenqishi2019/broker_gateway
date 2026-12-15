import asyncio
import json
import time
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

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


@pytest.fixture
async def working_engine(local_engine):
    engine, ref = local_engine
    policy = dict(engine.settings.policy(ref), allowed_symbols=["SZ.000001", "SH.600000"], max_daily_notional="50000")
    engine.settings.set_policy(ref, policy)
    snapshot = await engine.broker.snapshot(policy)
    engine.broker.snapshot = AsyncMock(side_effect=(deepcopy(snapshot) for _ in range(30)))
    engine.broker.place_order = AsyncMock(side_effect=({"status": "accepted", "order_id": str(i)} for i in range(1, 10)))
    return engine, ref, snapshot


async def test_concurrent_accepted_reserve_until_visible(working_engine):
    engine, ref, snapshot = working_engine
    snapshot.update(cash="2000", cash_balance="2000")
    first = order(ref)
    second = order(ref, command_id="second")
    second["payload"]["symbol"] = "600000.XSHG"
    results = await asyncio.gather(*(engine.handle(cmd) for cmd in (first, second, first, order(ref, command_id="third"))))
    assert [r["status"] for r in results] == ["accepted", "accepted", "accepted", "rejected"]
    assert results[0] == results[2] and "cash" in results[3]["error"]
    assert engine.broker.place_order.await_count == 2

    # One of the two accepted placements is now in the broker's freeze.
    snapshot.update(cash_balance="3000", cash="2000", frozen_cash="1000", orders=[
        {"order_id": "1", "side": 1, "symbol": "000001", "status": 2, "qty": "100", "cum_qty": "0", "price": "10"},
    ])
    restarted = ExecutionEngine(engine.settings, engine.store, engine.broker)
    restarted.enable()
    await restarted.snapshot(ref)
    assert (await restarted.handle(order(ref, command_id="fourth")))["status"] == "accepted"
    assert "cash" in (await restarted.handle(order(ref, command_id="fifth")))["error"]
    assert engine.broker.place_order.await_count == 3


async def test_partial_buy_and_cancel_restore_capacity(working_engine):
    engine, ref, snapshot = working_engine
    engine.settings.set_policy(ref, dict(engine.settings.policy(ref), max_position_notional="2500", max_daily_notional="3000"))
    assert (await engine.handle(order(ref)))["status"] == "accepted"
    partial = {"order_id": "1", "side": 1, "symbol": "000001", "status": 3, "qty": "100", "cum_qty": "50", "price": "10", "avg_fill_price": "10"}
    snapshot.update(cash_balance="2500", cash="2000", frozen_cash="500", orders=[partial],
                    positions=[{"stock_id": "000001.XSHE", "qty": "50", "available_qty": "0", "avg_cost": "10", "market_value": "0"}])
    await engine.snapshot(ref)
    events = engine.store.pending_events()
    assert [e["event_type"] for e in events[-3:]] == ["account_snapshot", "command_result", "account_snapshot"]
    assert events[-2]["payload"]["result"]["filled_qty"] == "50"
    assert events[-1]["payload"] == events[-3]["payload"]
    # The listing is temporarily absent. Keep the last confirmed 50-share
    # remainder reserved locally and spend only the other 1,000.
    snapshot.update(orders=[], cash="1500", cash_balance="1500", frozen_cash="0")
    assert (await engine.handle(order(ref, command_id="second")))["status"] == "accepted"
    snapshot.update(orders=[partial], cash="2000", cash_balance="2500", frozen_cash="500")
    engine.broker.cancel_order = AsyncMock(return_value={"order_id": "1", "status": "accepted", "cancel_requested": True})
    cancel = order(ref, command_id="cancel", operation="cancel_order", payload={"client_order_id": "cmd-1"})
    assert (await engine.handle(cancel))["status"] == "accepted"
    assert "total-position" in (await engine.handle(order(ref, command_id="third")))["error"]
    partial["status"] = 7
    snapshot.update(frozen_cash="0", cash="2500")
    assert (await engine.handle(order(ref, command_id="fourth")))["status"] == "accepted"
    for key in ("cmd-1", "cancel"):
        result = json.loads(engine.store.get_command(key)["result_json"])
        assert result["status"] == "cancelled" and result["result"]["filled_qty"] == "50"
    assert "daily" in (await engine.handle(order(ref, command_id="fifth")))["error"]


async def test_sellable_reservations_and_external_orders(working_engine):
    engine, ref, snapshot = working_engine
    position = {"stock_id": "000001.XSHE", "qty": "500", "available_qty": "300", "avg_cost": "10"}
    snapshot.update(positions=[position], orders=[
        {"order_id": "external", "side": 2, "symbol": "000001", "status": 2, "qty": "100", "cum_qty": "0"},
    ])
    sell = dict(order(ref)["payload"], side="SELL")
    snapshot["orders"][0]["qty"] = "400"
    assert "sellable" in (await engine.handle(order(ref, command_id="lag", payload=dict(sell, quantity="200"))))["error"]
    snapshot["orders"][0]["qty"] = "100"
    assert (await engine.handle(order(ref, payload=dict(sell, quantity="200"))))["status"] == "accepted"
    assert "sellable" in (await engine.handle(order(ref, command_id="excess", payload=dict(sell, quantity="200"))))["error"]

    # 100 shares sold, 100 still on order, another 100 in an external order
    # and 100 unsettled. The broker already reports the final 100 as sellable.
    position.update(qty="400", available_qty="100")
    snapshot["orders"].append({"order_id": "1", "side": 2, "symbol": "000001", "status": 3, "qty": "200", "cum_qty": "100", "avg_fill_price": "10"})
    assert (await engine.handle(order(ref, command_id="last", payload=sell)))["status"] == "accepted"
    assert "sellable" in (await engine.handle(order(ref, command_id="oversell", payload=sell)))["error"]
    other = dict(sell, symbol="600000.XSHG")
    assert "sellable" in (await engine.handle(order(ref, command_id="other", payload=other)))["error"]
    assert engine.broker.place_order.await_count == 2


async def test_uncertain_reports_block_until_recovered(working_engine):
    engine, ref, snapshot = working_engine
    engine.broker.place_order.side_effect = [UnknownOrder("lost receipt"), {"status": "accepted", "order_id": "next"}]
    original = order(ref)
    assert (await engine.handle(original))["status"] == "unknown"
    assert (await engine.handle(order(ref, command_id="blocked")))["status"] == "rejected"
    report = {"order_id": "1", "side": 1, "symbol": "000001", "status": 3, "qty": "100", "cum_qty": "40", "price": "10", "avg_fill_price": "9.99", "text": "bgw:cmd-1"}
    snapshot.update(orders=[report, dict(report, order_id="2")])
    assert (await engine.snapshot(ref))["status"] == "error"
    snapshot.update(orders=[report])
    assert (await engine.snapshot(ref))["status"] == "ready"
    assert (await engine.handle(original))["order_id"] == "1"
    for conflict in (dict(report, order_id="wrong"), dict(report, cum_qty="10"), dict(report, symbol="600000")):
        snapshot.update(orders=[conflict])
        assert (await engine.snapshot(ref))["status"] == "error"
        assert engine.store.get_command("cmd-1")["state"] == "unknown"
    snapshot.update(orders=[report])
    assert (await engine.snapshot(ref))["status"] == "ready"
    assert (await engine.handle(order(ref, command_id="recovered")))["status"] == "accepted"
    assert engine.broker.place_order.await_count == 2


async def test_reservations_capability_is_local(local_engine):
    engine, ref = local_engine
    public = (await engine.snapshot(ref))["policy"]
    assert public["order_reservations"] is public["expiry_verification"] is True
    policy = engine.settings.policy(ref)
    flags = {"order_reservations": True, "expiry_verification": True}
    assert flags.keys().isdisjoint(policy)
    engine.settings.set_policy(ref, dict(policy, market="HK", **flags, allowed_symbols=["HK.00001"]))
    assert flags.keys().isdisjoint((await engine.snapshot(ref))["policy"])
    engine.store.begin_command(order(ref))
    engine.store.finish_command("cmd-1", {"command_id": "cmd-1", "order_id": "1", "status": "accepted"})
    hk = dict(order(ref)["payload"], symbol="HK.00001")
    assert "working order" in (await engine.handle(order(ref, command_id="hk", payload=hk)))["error"]
    engine.settings.set_policy(ref, dict(policy, environment="REAL", **flags))
    assert flags.keys().isdisjoint((await engine.snapshot(ref))["policy"])


async def test_external_buy_holds_and_limit(working_engine):
    engine, ref, snapshot = working_engine
    external = {"order_id": "other", "side": 1, "symbol": "600000", "status": 3, "qty": "200", "cum_qty": "100", "price": "10", "avg_fill_price": "10"}
    snapshot.update(cash_balance="1999", frozen_cash="500", cash="1499", orders=[external])
    assert "cash" in (await engine.handle(order(ref)))["error"]
    snapshot.update(cash_balance="2000", cash="1500")
    assert (await engine.handle(order(ref, command_id="fits")))["status"] == "accepted"
    external.pop("price")
    snapshot.update(cash="5000")
    assert (await engine.handle(order(ref, command_id="malformed")))["status"] == "rejected"
    assert engine.broker.place_order.await_count == 1


@pytest.mark.parametrize("bad_id", [None, "", "0", "None", " "])
async def test_unclear_mutation_receipts(working_engine, bad_id):
    engine, ref, snapshot = working_engine
    engine.broker.place_order.side_effect = [{"status": "accepted", "order_id": bad_id}]
    original = order(ref)
    assert (await engine.handle(original))["status"] == "unknown"
    assert (await engine.snapshot(ref))["status"] == "error"
    report = {"order_id": "1", "side": 1, "symbol": "000001", "status": 2, "qty": "100", "cum_qty": "0", "price": "10", "text": "bgw:cmd-1"}
    snapshot["orders"] = [report]
    assert (await engine.snapshot(ref))["status"] == "ready"
    assert (await engine.handle(original))["order_id"] == "1"
    engine.broker.cancel_order = AsyncMock(return_value={"status": "accepted", "order_id": "wrong"})
    cancel = order(ref, command_id="cancel", operation="cancel_order", payload={"client_order_id": "cmd-1"})
    assert (await engine.handle(cancel))["status"] == "unknown"
    assert (await engine.snapshot(ref))["status"] == "error"
    report["status"] = 5
    assert (await engine.snapshot(ref))["status"] == "ready"
    assert (await engine.handle(cancel))["status"] == "cancelled"
    assert engine.broker.place_order.await_count == engine.broker.cancel_order.await_count == 1


async def test_interrupted_submission_recovers(working_engine):
    engine, ref, snapshot = working_engine
    engine.broker.place_order.side_effect = asyncio.CancelledError
    original = order(ref)
    with pytest.raises(asyncio.CancelledError):
        await engine.handle(original)
    assert (await engine.handle(original))["status"] == "unknown"
    assert (await engine.snapshot(ref))["status"] == "error"
    snapshot["orders"] = [{"order_id": "3", "text": "bgw:cmd-1", "status": 2, "qty": "100", "cum_qty": "0", "price": "10"}]
    assert (await engine.snapshot(ref))["status"] == "ready"
    assert (await engine.handle(original))["status"] == "accepted"
    assert engine.broker.place_order.await_count == 1


@pytest.mark.parametrize("invalid", [
    {"status": 4, "cum_qty": "100"},
    {"status": 4, "cum_qty": "100", "avg_fill_price": "NaN"},
    {"status": 3, "cum_qty": "50", "avg_fill_price": "Infinity"},
    {"status": 7, "cum_qty": "50", "avg_fill_price": "0"},
    {"status": 7, "cum_qty": "50", "avg_fill_price": "-1"},
    {"status": 7, "cum_qty": "50.5", "avg_fill_price": "10"},
])
async def test_incomplete_fill_recovery(working_engine, invalid):
    engine, ref, snapshot = working_engine
    assert (await engine.handle(order(ref)))["status"] == "accepted"
    report = {"order_id": "1", "side": 1, "symbol": "000001", "qty": "100", "price": "10"}
    snapshot["orders"] = [dict(report, status=3, cum_qty="40", avg_fill_price="9.99")]
    engine.broker.cancel_order = AsyncMock(return_value={"status": "accepted", "order_id": "1"})
    cancel = order(ref, command_id="cancel", operation="cancel_order", payload={"client_order_id": "cmd-1"})
    assert (await engine.handle(cancel))["status"] == "accepted"
    assert (await engine.snapshot(ref))["status"] == "ready"
    snapshot["orders"] = [dict(report, **invalid)]
    assert (await engine.snapshot(ref))["status"] == "error"
    for command_id in ("cmd-1", "cancel"):
        result = json.loads(engine.store.get_command(command_id)["result_json"])
        assert result["status"] == "unknown"
        assert result["result"]["filled_qty"] == "40"
        assert result["result"]["avg_fill_price"] == "9.99"
    snapshot["orders"] = [dict(report, status=7, cum_qty="50", avg_fill_price="9.98")]
    assert (await engine.snapshot(ref))["status"] == "ready"
    for command_id in ("cmd-1", "cancel"):
        result = json.loads(engine.store.get_command(command_id)["result_json"])
        assert result["status"] == "cancelled"
        assert result["result"]["filled_qty"] == "50"
        assert result["result"]["avg_fill_price"] == "9.98"


async def test_settlement_hold_survives_restart(working_engine):
    engine, ref, snapshot = working_engine
    position = {"stock_id": "000001.XSHE", "qty": "1000", "available_qty": "300", "avg_cost": "10"}
    snapshot["positions"] = [position]
    assert (await engine.snapshot(ref))["positions"][0]["unsettled_qty"] == "700"
    sell = dict(order(ref)["payload"], side="SELL", quantity="200")
    assert (await engine.handle(order(ref, payload=sell)))["status"] == "accepted"
    report = {"order_id": "1", "side": 2, "symbol": "000001", "qty": "200", "price": "10", "status": 2, "cum_qty": "0"}
    snapshot["orders"] = [report]
    # The order is visible before the broker's available figure has moved.
    assert "sellable" in (await engine.handle(order(ref, command_id="lag", payload=sell)))["error"]
    restarted = ExecutionEngine(engine.settings, Store(engine.store.path), engine.broker)
    restarted.enable()
    assert (await restarted.snapshot(ref))["positions"][0]["unsettled_qty"] == "700"
    assert "sellable" in (await restarted.handle(order(ref, command_id="lag-again", payload=sell)))["error"]
    position["available_qty"] = "100"
    frozen = (await restarted.snapshot(ref))["positions"][0]
    assert frozen["unsettled_qty"] == "700" and frozen["available_qty"] == "100"
    remaining = order(ref, command_id="remaining", payload=dict(sell, quantity="100"))
    assert (await restarted.handle(remaining))["status"] == "accepted"
    assert "sellable" in (await restarted.handle(order(ref, command_id="over", payload=remaining["payload"])))["error"]
    report["status"] = 5
    position["available_qty"] = "300"
    assert (await restarted.handle(order(ref, command_id="released", payload=sell)))["status"] == "accepted"
    snapshot["orders"].extend([dict(report, order_id="2", qty="100"), dict(report, order_id="3")])
    position["available_qty"] = "1000"
    assert (await restarted.snapshot(ref))["positions"][0]["unsettled_qty"] == "0"
    # A manual sale on a different stock does not suppress this stock's update.
    snapshot["orders"] = [dict(report, order_id="manual", status=2, symbol="600000")]
    position["available_qty"] = "400"
    assert (await restarted.snapshot(ref))["positions"][0]["unsettled_qty"] == "600"
    snapshot["orders"][0]["symbol"] = "000001"
    position["available_qty"] = "200"
    assert (await restarted.snapshot(ref))["positions"][0]["unsettled_qty"] == "600"


async def test_settlement_floor_scope(local_engine):
    engine, ref = local_engine
    observe = engine.store.unsettled_quantities
    holdings = {"000001.XSHE": 700, "600000.XSHG": 100}
    pending = dict.fromkeys(holdings)
    empty = dict.fromkeys(holdings, 0)
    assert observe(ref, "2026-12-15", holdings) == holdings
    assert observe("other", "2026-12-15", pending) == empty
    assert observe(ref, "2026-12-15", pending) == holdings
    assert observe(ref, "2026-12-16", pending) == empty
    assert observe(ref, "2026-12-16", holdings) == holdings
    assert observe(ref, "2026-12-16", {}) == {}
    assert observe(ref, "2026-12-16", pending) == empty
