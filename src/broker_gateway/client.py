"""Outbound authenticated WebSocket with durable event resume and bounded execution."""
from __future__ import annotations

import asyncio
import hashlib
import json
import random
import time
from datetime import datetime, timezone

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

from .auto_renew import extend_if_due
from .config import parse_time, read_private, secure_write, validate_url
from .errors import AuthenticationRequired, GatewayError


class NoRedirectConnect(connect):
    def process_redirect(self, exc: Exception) -> Exception:
        # Auth is sent after the handshake; even a WSS-to-WSS redirect must not
        # redirect a device token to a different operator.
        return exc


def decode_message(raw: str | bytes) -> dict:
    if len(raw) > 65536:
        raise GatewayError("protocol message exceeds size limit")
    value = json.loads(raw)
    if not isinstance(value, dict) or not isinstance(value.get("type"), str):
        raise GatewayError("invalid protocol envelope")
    if value["type"] == "error":
        if value.get("code") in ("authentication_failed", "revoked", "token_expired"):
            raise AuthenticationRequired("gateway authorization expired or revoked; pair again locally")
        raise GatewayError("platform rejected gateway message: " + str(value.get("code", "unknown")))
    return value


def connect_socket(url: str):
    return NoRedirectConnect(validate_url(url), open_timeout=10, close_timeout=5, ping_interval=20, ping_timeout=20, max_size=65536, compression=None)


async def pair(settings, code: str) -> dict:
    settings.load()
    previous = read_private(settings.credentials_path)
    async with connect_socket(settings.data["url"]) as websocket:
        await websocket.send(json.dumps({"type": "pair", "protocol": 1, "code": code, "name": settings.data["name"]}))
        response = decode_message(await asyncio.wait_for(websocket.recv(), timeout=10))
        if response["type"] != "paired" or not all(response.get(key) for key in ("gateway_id", "device_token", "expires_at", "owner")):
            raise GatewayError("invalid pairing response")
        owner = response["owner"]
        if not isinstance(owner, dict) or type(owner.get("id")) is not int:
            raise GatewayError("invalid pairing owner")
        if previous.get("owner") and previous["owner"].get("id") != owner["id"]:
            raise GatewayError("existing local gateway cannot be reassigned to another platform account")
        if previous.get("gateway_id") and previous["gateway_id"] != response["gateway_id"]:
            raise GatewayError("renew this gateway with a code for the same device; use a separate state directory for a new device")
        credentials = {key: response[key] for key in ("gateway_id", "device_token", "expires_at", "owner")}
        credentials.update(url=settings.data["url"], confirmed=False)
        with settings.policy_lock:
            secure_write(settings.credentials_path, credentials)
        await websocket.send(json.dumps({"type": "pair_ack"}))
        ready = decode_message(await asyncio.wait_for(websocket.recv(), timeout=10))
        if ready["type"] != "ready":
            raise GatewayError("pairing confirmation was not accepted")
        credentials["confirmed"] = True
        with settings.policy_lock:
            secure_write(settings.credentials_path, credentials)
        return {"gateway_id": credentials["gateway_id"], "owner": credentials["owner"], "expires_at": credentials["expires_at"]}


class GatewayClient:
    def __init__(self, settings, store, engine):
        self.settings, self.store, self.engine = settings, store, engine
        self.acked_seq = 0
        self.sent_seq = 0
        self.last_send = 0.0
        self.sequence = 0

    async def run(self) -> None:
        delay = 1.0
        while True:
            try:
                await self.session()
                delay = 1.0
            except AuthenticationRequired:
                raise
            except (OSError, ConnectionClosed, asyncio.TimeoutError, GatewayError, InvalidStatus) as error:
                self.engine.disable()
                if isinstance(error, InvalidStatus):
                    status = error.response.status_code
                    if status not in (500, 502, 503, 504):
                        raise GatewayError(f"平台拒绝网关连接（HTTP {status}），已停止重连。") from None
                print("网关连接不可用，已停止新委托，等待重新连接。", flush=True)
                await asyncio.sleep(delay + random.random())
                delay = min(30.0, delay * 2)

    async def session(self) -> None:
        self.settings.load()
        credentials = read_private(self.settings.credentials_path)
        if not credentials.get("confirmed") or parse_time(credentials["expires_at"]) <= datetime.now(timezone.utc):
            raise AuthenticationRequired("gateway pairing is missing, incomplete or expired")
        if credentials.get("url") != self.settings.data["url"]:
            raise AuthenticationRequired("connection address changed; pair at the new address locally")
        async with connect_socket(self.settings.data["url"]) as websocket:
            await websocket.send(json.dumps({"type": "resume", "protocol": 1, "gateway_id": credentials["gateway_id"], "device_token": credentials["device_token"]}))
            ready = decode_message(await asyncio.wait_for(websocket.recv(), 10))
            if ready["type"] != "ready":
                raise GatewayError("invalid resume response")
            self.acked_seq = int(ready.get("last_event_seq", 0))
            if self.acked_seq > self.store.last_seq():
                raise AuthenticationRequired("local event ledger is incomplete; restore it before reconnecting")
            self.store.ack(self.acked_seq)
            self.sent_seq = self.acked_seq
            self.engine.enable(int(ready.get("lease_seconds", 60)))
            queue = asyncio.Queue(maxsize=20)
            tasks = [asyncio.create_task(self.receive(websocket, queue)), asyncio.create_task(self.heartbeat(websocket, credentials)), asyncio.create_task(self.sync(credentials)), asyncio.create_task(self.upload(websocket)), asyncio.create_task(self.execute(queue))]
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                self.engine.disable()
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    async def receive(self, websocket, queue) -> None:
        async for raw in websocket:
            message = decode_message(raw)
            if message["type"] == "heartbeat_ack":
                self.engine.touch()
            elif message["type"] == "event_ack":
                seq = int(message["seq"])
                if seq > self.sent_seq or seq < self.acked_seq:
                    raise GatewayError("invalid event acknowledgement")
                self.acked_seq = seq
                self.store.ack(seq)
            elif message["type"] == "command":
                if message.get("operation") == "pause_new_orders":
                    self.engine.pause_locally(message)
                await queue.put(message)
            elif message["type"] == "verify_expired":
                await queue.put(message)
            else:
                raise GatewayError("unsupported platform message")
        self.engine.disable()

    async def heartbeat(self, websocket, credentials: dict) -> None:
        while True:
            if parse_time(credentials["expires_at"]) <= datetime.now(timezone.utc):
                raise AuthenticationRequired("gateway device token expired")
            if time.monotonic() - self.engine.last_ack >= self.engine.lease_seconds:
                self.engine.disable()
                raise GatewayError("platform heartbeat lease expired")
            self.sequence += 1
            await websocket.send(json.dumps({"type": "heartbeat", "sequence": self.sequence, "broker_status": self.engine.broker_status}))
            await asyncio.sleep(20)

    async def sync_account(self, account_ref: str, credentials: dict) -> dict:
        snapshot = await self.engine.snapshot(account_ref)
        if extend_if_due(self.engine, account_ref, snapshot, credentials):
            self.engine.synced.discard(account_ref)
            snapshot = await self.engine.snapshot(account_ref)
        return snapshot

    async def sync(self, credentials: dict) -> None:
        while True:
            policies = self.settings.load().get("accounts", {})
            status = "ready" if policies else "syncing"
            async with self.engine.lock:
                for account_ref in policies:
                    try:
                        snapshot = await self.sync_account(account_ref, credentials)
                        if snapshot["status"] in ("error", "auth_required"):
                            status = snapshot["status"]
                    except AuthenticationRequired:
                        self.engine.synced.discard(account_ref)
                        status = "auth_required"
                        self.store.emit("account_status", {"account_ref": account_ref, "status": "auth_required"})
                    except Exception:
                        self.engine.synced.discard(account_ref)
                        status = "error"
                        self.store.emit("account_status", {"account_ref": account_ref, "status": "error"})
            self.engine.broker_status = status
            await asyncio.sleep(30)

    async def upload(self, websocket) -> None:
        while True:
            if self.sent_seq <= self.acked_seq or time.monotonic() - self.last_send >= 10:
                rows = self.store.pending_events(self.acked_seq, limit=1)
                if rows:
                    raw = json.dumps(rows[0], allow_nan=False)
                    if len(raw.encode()) > 65536:
                        self.engine.disable()
                        raise GatewayError("account event exceeds protocol size; local reconciliation required")
                    self.sent_seq = rows[0]["seq"]
                    await websocket.send(raw)
                    self.last_send = time.monotonic()
            await asyncio.sleep(0.1)

    async def execute(self, queue) -> None:
        while True:
            command = await queue.get()
            try:
                if command.get("type") == "verify_expired":
                    async with self.engine.lock:
                        self.verify_expired(command)
                else:
                    await self.engine.handle(command)
            finally:
                queue.task_done()

    def verify_expired(self, message: dict) -> None:
        """Check an old delivery using this journal only. Never replay a mutation."""
        ref, key = message["account_ref"], message["command_id"]
        policy = self.settings.policy(ref)
        seq = message.get("checkpoint_seq")
        if (not isinstance(key, str) or not key or message.get("operation") not in ("place_order", "cancel_order")
                or policy.get("environment") != "SIMULATE" or policy.get("market") != "CN"
                or policy.get("allowed_run_id") != message.get("run_id")
                or policy.get("binding_epoch") != message.get("binding_epoch")
                or type(seq) is not int or not 0 < seq <= self.acked_seq
                or parse_time(message["expires_at"]) > datetime.now(timezone.utc)):
            return
        self.engine.require_connected(ref)
        events = self.store.pending_events(seq - 1, limit=1)
        if not events or events[0]["seq"] != seq:
            return
        event = events[0]
        serialized = json.dumps(event["payload"], sort_keys=True, separators=(",", ":"), allow_nan=False)
        digest = hashlib.sha256((event["event_type"] + ":" + serialized).encode()).hexdigest()
        if digest != message.get("checkpoint_hash"):
            return
        # Every mutation has a durable journal entry *before* its broker call.
        # Old queue workers are joined at disconnect. A matching ledger with
        # no entry can therefore confirm non-delivery of this expired command.
        row = self.store.get_command(key)
        if row is None:
            result = {"command_id": key, "status": "expired", "error": "expired before local submission"}
        else:
            original = json.loads(row["command_json"])
            fields = ("account_ref", "run_id", "binding_epoch", "operation", "expires_at")
            if not row["result_json"] or any(original.get(k) != message.get(k) for k in fields):
                return
            result = json.loads(row["result_json"])
        self.store.emit("command_result", result)
