"""Local authority, a durable order journal and fail-closed submission gates."""
from __future__ import annotations

import asyncio
import json
from functools import partial
import time
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from .adapters.futu import normalize_symbol
from .auto_renew import public_renewal
from .channels import EXECUTION_BROKERS
from .config import decimal_value, parse_time, utc_now
from .errors import AuthenticationRequired, BrokerRejected, GatewayError, UnknownOrder
from .reservations import check_report, order_resources, settlement_observations, validated_fill


class ExecutionEngine:
    def __init__(self, settings, store, broker):
        self.settings, self.store, self.broker = settings, store, broker
        self.connected = False
        self.synced = set()
        self.last_ack = 0.0
        self.lease_seconds = 60
        self.lock = asyncio.Lock()
        self.broker_status = "syncing"
        self.store.recover()

    def enable(self, lease_seconds: int = 60) -> None:
        self.connected = True
        self.lease_seconds = min(60, max(5, lease_seconds))
        self.last_ack = time.monotonic()
        self.synced.clear()

    def disable(self) -> None:
        self.connected = False
        self.synced.clear()

    def touch(self) -> None:
        self.last_ack = time.monotonic()

    def require_connected(self, account_ref: str, require_synced: bool = True) -> None:
        if not self.connected or time.monotonic() - self.last_ack > self.lease_seconds:
            self.disable()
            raise GatewayError("platform connection lease is unavailable")
        if require_synced and account_ref not in self.synced:
            raise GatewayError("account must be reconciled before execution")

    def _annotate_settlement(self, snapshot: dict, commands: list[dict]) -> None:
        day = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
        observations = settlement_observations(snapshot, commands)
        floors = self.store.unsettled_quantities(snapshot["account_ref"], day, observations)
        snapshot["positions"] = [
            dict(p, unsettled_qty=str(min(int(decimal_value(p["qty"])), floors[p["stock_id"]])))
            for p in snapshot["positions"]
        ]

    async def snapshot(self, account_ref: str) -> dict:
        policy = self.settings.policy(account_ref)
        if policy["broker"] != self.broker.name:
            raise GatewayError("broker changed, restart using its own state directory")
        commands = self.store.commands(account_ref, unresolved_only=True)
        since = min((row["created_at"] for row in commands), default=None)
        if self.broker.name == "tiger_paper":
            # Tiger history filters on placement time, even for a later cancellation.
            for row in commands:
                command = json.loads(row["command_json"])
                if command["operation"] == "cancel_order":
                    original = self.store.get_command(command["payload"]["client_order_id"])
                    if original and original["account_ref"] == account_ref and original["run_id"] == row["run_id"]:
                        since = min(since, original["created_at"])
        snapshot = await self.broker.snapshot(policy, history_since=since)
        orders = snapshot.get("orders", [])
        unresolved = any(row["state"] in ("unknown", "submitting") for row in commands)
        expired = bool(policy.get("authorization_expires_at") and parse_time(policy["authorization_expires_at"]) <= datetime.now(timezone.utc))
        needs_auth = expired or snapshot.get("status") == "auth_required"
        normal_status = "auth_required" if needs_auth else ("ready" if policy.get("execution_enabled") and policy.get("allowed_run_id") else "paused")
        status = "error" if unresolved else normal_status
        snapshot["orders"] = [row for row in orders if row.get("status") in (1, 2, 3)]
        public_policy = {k: v for k, v in policy.items() if k not in (
            "futu_cn_simulate", "futu_write_denied", "order_reservations", "expiry_verification",
            "auto_renew", "auto_renew_until",
        )}
        if self.broker.name not in EXECUTION_BROKERS:
            if any(snapshot.get(key) != policy[key] for key in
                   ("broker", "account_ref", "broker_account_id", "environment", "market")):
                raise GatewayError("read-only account mismatch")
            public_policy = {"execution_enabled": False}
        elif policy["environment"] == "SIMULATE" and policy["market"] == "CN":
            public_policy["order_reservations"] = True
            public_policy["expiry_verification"] = True
            if self.broker.name == "futu":
                public_policy.update(public_renewal(self.settings, account_ref, policy, snapshot))
        snapshot.update(account_ref=account_ref, allowed_run_id=policy.get("allowed_run_id"), binding_epoch=policy.get("binding_epoch", 1), policy=public_policy, status=status)
        if public_policy.get("order_reservations"):
            self._annotate_settlement(snapshot, commands)
        # The platform must receive the new holdings before a terminal command
        # clears its outstanding-order gate. Events are durably sequenced.
        seq = self.store.emit("account_snapshot", snapshot)
        await self.reconcile(account_ref, orders)
        remaining = self.store.commands(account_ref, True)
        unresolved = any(row["state"] in ("unknown", "submitting") for row in remaining)
        final_status = "error" if unresolved else normal_status
        # A changed command result needs a following snapshot even when the
        # account remained ready (partial fills, cancellations, new receipts).
        if final_status != status or self.store.last_seq() != seq:
            snapshot["status"] = final_status
            if public_policy.get("order_reservations"):
                self._annotate_settlement(snapshot, remaining)
            self.store.emit("account_snapshot", snapshot)
        if unresolved or needs_auth:
            self.synced.discard(account_ref)
        else:
            self.synced.add(account_ref)
        return snapshot

    async def reconcile(self, account_ref: str, orders: list[dict]) -> None:
        cn = self.settings.policy(account_ref)["market"] == "CN"
        for row in self.store.commands(account_ref, unresolved_only=True):
            command = json.loads(row["command_json"])
            if command["operation"] not in ("place_order", "cancel_order"):
                continue
            previous = json.loads(row["result_json"] or "{}")
            order_id = previous.get("order_id")
            if not order_id and command["operation"] == "cancel_order":
                target = self.store.get_command(command.get("payload", {}).get("client_order_id", ""))
                if target and target["account_ref"] == account_ref and target["run_id"] == command["run_id"]:
                    order_id = json.loads(target["result_json"] or "{}").get("order_id")
            matches = [order for order in orders if (order_id and str(order["order_id"]) == str(order_id)) or (command["operation"] == "place_order" and order.get("text") == "bgw:" + row["command_id"])]
            if not matches:
                continue
            order = matches[0]
            status = {1: "accepted", 2: "accepted", 3: "accepted", 4: "filled", 5: "cancelled", 6: "rejected", 7: "cancelled"}.get(order.get("status"))
            try:
                if len(matches) != 1 or not status:
                    raise GatewayError("ambiguous broker order report")
                if command["operation"] == "cancel_order" and status == "accepted" and row["state"] != "accepted":
                    # A working target alone cannot confirm a lost cancel receipt.
                    continue
                if cn and command["operation"] == "place_order":
                    marker = order.get("text") or ""
                    if marker.startswith("bgw:") and marker != "bgw:" + row["command_id"]:
                        raise GatewayError("broker order marker conflicts with confirmed ID")
                    check_report(command["payload"], previous, order)
                elif cn:
                    validated_fill(order)
            except GatewayError:
                self.store.finish_command(row["command_id"], dict(previous, command_id=row["command_id"], status="unknown", error="broker order requires reconciliation"))
                continue
            result = {"command_id": row["command_id"], "status": status, "order_id": str(order["order_id"]), "result": {"filled_qty": str(order.get("cum_qty", "0")), "avg_fill_price": str(order.get("avg_fill_price", "0")), "quantity": str(order.get("qty", "0")), "partial": order.get("status") in (3, 7), "cumulative_fills_only": True}}
            self.store.finish_command(row["command_id"], result)

    async def handle(self, command: dict) -> dict:
        async with self.lock:
            command_id = command.get("command_id", "")
            if not isinstance(command_id, str) or not command_id or len(command_id) > 80:
                raise GatewayError("invalid command identifier")
            for key in ("run_id", "account_ref", "operation", "expires_at"):
                if not isinstance(command.get(key), str) or not command[key]:
                    raise GatewayError("invalid command envelope")
            existing = self.store.get_command(command_id)
            if existing:
                old = self.store.begin_command(command)
                self.store.emit("command_result", old)
                return old
            result = {"command_id": command_id, "status": "rejected"}
            started = False
            try:
                if self.broker.name not in EXECUTION_BROKERS:
                    raise GatewayError("read-only broker")
                policy = self.settings.policy(command["account_ref"])
                self.require_connected(command["account_ref"], require_synced=command["operation"] == "place_order")
                if parse_time(command["expires_at"]) <= datetime.now(timezone.utc):
                    result["status"] = "expired"
                    raise GatewayError("command has expired")
                if policy.get("environment") != "SIMULATE" or policy.get("broker") != self.broker.name:
                    raise GatewayError("only the locally selected simulation account is supported")
                if policy.get("allowed_run_id") != command["run_id"] or int(policy.get("binding_epoch", 1)) != command.get("binding_epoch", 1):
                    raise GatewayError("run or binding does not match local authorization")
                if command["operation"] not in ("place_order", "cancel_order", "get_account_snapshot", "sync_account", "list_orders", "get_order", "pause_new_orders"):
                    raise GatewayError("unsupported operation")
                notional = Decimal(0)
                if command["operation"] == "place_order":
                    if not policy.get("execution_enabled"):
                        raise GatewayError("local execution is paused")
                    snapshot = await self.snapshot(command["account_ref"])
                    if snapshot["status"] != "ready":
                        raise GatewayError("account must be authorized and reconciled before execution")
                    notional = self.validate_order(command, policy, snapshot)
                zone = {"CN": "Asia/Shanghai", "HK": "Asia/Hong_Kong", "US": "America/New_York"}[policy["market"]]
                day = datetime.now(ZoneInfo(zone)).date().isoformat()
                # Check again after any broker queries and immediately before mutation.
                current = self.settings.policy(command["account_ref"])
                self.require_connected(command["account_ref"], require_synced=command["operation"] == "place_order")
                if current != policy or parse_time(command["expires_at"]) <= datetime.now(timezone.utc):
                    raise GatewayError("authorization changed or command expired during validation")
                old = self.store.begin_command(command, str(notional), day)
                if old is not None:
                    return old
                started = True
                result.update(await self._dispatch(command, policy))
                if command["operation"] in ("place_order", "cancel_order") and result["status"] in ("filled", "cancelled"):
                    try:
                        await self.snapshot(command["account_ref"])
                        reconciled = self.store.get_command(command_id)
                        if reconciled["state"] in ("filled", "cancelled", "unknown"):
                            return json.loads(reconciled["result_json"])
                    except Exception:
                        self.synced.discard(command["account_ref"])
                        self.broker_status = "error"
                        self.store.emit("account_status", {"account_ref": command["account_ref"], "status": "error"})
            except AuthenticationRequired:
                self.broker_status = "auth_required"
                result.update(status="rejected", error="broker authorization must be renewed locally")
            except (BrokerRejected, GatewayError, ValueError, KeyError) as error:
                result["error"] = str(error) if isinstance(error, GatewayError) else "invalid command data"
                if isinstance(error, UnknownOrder):
                    result["status"] = "unknown" if started else "rejected"
            except asyncio.CancelledError:
                if started:
                    self.store.finish_command(command_id, {"command_id": command_id, "status": "unknown", "error": "submission interrupted; reconcile before retry"})
                raise
            except Exception:
                result.update(status="unknown" if started else "rejected", error="execution requires local reconciliation")
            if not started:
                old = self.store.begin_command(command)
                if old is not None:
                    return old
            self.store.finish_command(command_id, result)
            return result

    def validate_order(self, command: dict, policy: dict, snapshot: dict) -> Decimal:
        payload = command.get("payload", {})
        symbol = normalize_symbol(payload["symbol"], policy["market"])
        if payload.get("side") not in ("BUY", "SELL"):
            raise GatewayError("only BUY or SELL is supported")
        if symbol not in policy.get("allowed_symbols", []):
            raise GatewayError("symbol not approved locally")
        qty, price = decimal_value(payload["quantity"], True), decimal_value(payload["limit_price"], True)
        lot = decimal_value(policy["lot_size"], True)
        if qty != qty.to_integral_value() or qty % lot:
            raise GatewayError("quantity violates local equity lot size")
        if price % decimal_value(policy.get("tick_size", "0.01"), True):
            raise GatewayError("price violates local minimum tick")
        notional = qty * price
        if notional > decimal_value(policy["max_order_notional"], True):
            raise GatewayError("local per-order limit exceeded")
        zone = {"CN": "Asia/Shanghai", "HK": "Asia/Hong_Kong", "US": "America/New_York"}[policy["market"]]
        day = datetime.now(ZoneInfo(zone)).date().isoformat()
        spent = sum((decimal_value(v) for v in self.store.daily_reserved(command["account_ref"], day)), Decimal(0))
        if spent + notional > decimal_value(policy["max_daily_notional"], True):
            raise GatewayError("local daily gross-order limit exceeded")
        outstanding = self.store.commands(command["account_ref"], unresolved_only=True)
        if policy["market"] == "CN" and policy["environment"] == "SIMULATE":
            cash, sellable, pending_buy = order_resources(snapshot, outstanding)
            available = sellable.get(symbol, Decimal(0))
        else:
            if outstanding:
                raise GatewayError("an unresolved or working order blocks additional orders")
            cash, pending_buy = decimal_value(snapshot["cash"]), Decimal(0)
            available = sum((decimal_value(p["available_qty"]) for p in snapshot["positions"] if p["stock_id"] == symbol), Decimal(0))
        value = Decimal(0)
        for position in snapshot["positions"]:
            market_value = decimal_value(position.get("market_value") or 0)
            if market_value <= 0:
                market_value = decimal_value(position["qty"]) * decimal_value(position["avg_cost"])
            value += max(market_value, Decimal(0))
        if payload["side"] == "BUY" and value + pending_buy + notional > decimal_value(policy["max_position_notional"], True):
            raise GatewayError("local total-position limit exceeded")
        if payload["side"] == "BUY" and notional > cash:
            raise GatewayError("insufficient available cash; margin is disabled")
        if payload["side"] == "SELL" and qty > available:
            raise GatewayError("insufficient sellable position; short selling is disabled")
        return notional

    def require_submit(self, command: dict, policy: dict) -> None:
        new_order = command["operation"] == "place_order"
        self.require_connected(command["account_ref"], require_synced=new_order)
        current = self.settings.policy(command["account_ref"])
        identity_keys = ("account_ref", "broker_account_id", "broker", "environment", "market", "allowed_run_id", "binding_epoch")
        changed = current != policy if new_order else any(current.get(key) != policy.get(key) for key in identity_keys)
        if changed:
            raise GatewayError("local authorization changed before broker submission")
        if parse_time(command["expires_at"]) <= datetime.now(timezone.utc):
            raise GatewayError("command expired before broker submission")
        if new_order and policy.get("authorization_expires_at") and parse_time(policy["authorization_expires_at"]) <= datetime.now(timezone.utc):
            raise GatewayError("local trading authorization expired")

    def pause_locally(self, command: dict) -> None:
        policy = self.settings.policy(command["account_ref"])
        if policy.get("allowed_run_id") != command["run_id"] or policy.get("binding_epoch", 1) != command.get("binding_epoch", 1):
            raise GatewayError("pause does not match authorized run")
        policy["execution_enabled"] = False
        self.settings.set_policy(command["account_ref"], policy)

    def _receipt(self, answer: dict, command: dict, target: str | None = None) -> dict:
        order_id = answer.get("order_id")
        if (not isinstance(order_id, str) or order_id != order_id.strip()
                or order_id.lower() in ("", "0", "none", "null")
                or answer.get("status") not in ("accepted", "filled", "cancelled")):
            raise UnknownOrder("inconclusive broker receipt")
        if target is not None:
            if target != order_id:
                raise UnknownOrder("cancellation receipt does not match the target")
        else:
            for row in self.store.commands(command["account_ref"], unresolved_only=True):
                if json.loads(row["result_json"] or "{}").get("order_id") == order_id:
                    raise UnknownOrder("broker reused an outstanding order identity")
        return {"status": answer["status"], "order_id": order_id, "result": answer}

    async def _dispatch(self, command: dict, policy: dict) -> dict:
        operation, payload = command["operation"], command.get("payload", {})
        if operation == "pause_new_orders":
            self.pause_locally(command)
            return {"status": "accepted", "result": {"paused": True}}
        if operation == "place_order":
            answer = await self.broker.place_order(policy, payload, command["command_id"], before_submit=partial(self.require_submit, command, policy))
            return self._receipt(answer, command)
        if operation in ("cancel_order", "get_order"):
            target = self.store.get_command(payload.get("client_order_id", ""))
            if not target or target["account_ref"] != command["account_ref"] or target["run_id"] != command["run_id"]:
                raise GatewayError("cancel target must be an order from this run")
            original = json.loads(target["command_json"])
            previous = json.loads(target["result_json"] or "{}")
            if original["operation"] != "place_order":
                raise GatewayError("target must be a local place-order command")
            if operation == "get_order":
                await self.snapshot(command["account_ref"])
                refreshed = self.store.get_command(payload["client_order_id"])
                return {"status": "accepted", "result": json.loads(refreshed["result_json"] or "{}")}
            if not previous.get("order_id"):
                raise GatewayError("cancel target has no confirmed broker order identity")
            context = {}
            if self.broker.name == "tiger_paper":
                if (target["state"] != "accepted"
                        or original.get("binding_epoch", 1) != command.get("binding_epoch", 1)):
                    raise GatewayError("Tiger cancellation requires an active order from this binding")
                context = {"original": original, "previous": previous}
            answer = await self.broker.cancel_order(policy, previous["order_id"],
                                                    before_submit=partial(self.require_submit, command, policy), **context)
            return self._receipt(answer, command, previous["order_id"])
        if operation in ("get_account_snapshot", "sync_account"):
            return {"status": "accepted", "result": await self.snapshot(command["account_ref"])}
        return {"status": "accepted", "result": {"orders": await self.broker.list_orders(policy)}}
