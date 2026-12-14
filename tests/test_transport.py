import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from websockets.asyncio.server import serve

from broker_gateway.adapters.mock import MockBroker
from broker_gateway.client import GatewayClient, pair
from broker_gateway.config import Settings, read_private, secure_write, validate_url
from broker_gateway.errors import AuthenticationRequired, GatewayError
from broker_gateway.execution import ExecutionEngine
from broker_gateway.store import Store
from test_execution import order, local_engine


def test_connection_url_restrictions():
    assert validate_url("wss://121.41.55.206/api/gateways/v1/connect")
    assert validate_url("ws://127.0.0.1:8765/connect")
    for url in ("ws://example.org/connect", "wss://example.org/connect?token=secret", "wss://user:pass@example.org/connect", "https://example.org/connect"):
        with pytest.raises(GatewayError):
            validate_url(url)


def test_credentials_private_permissions(tmp_path):
    path = tmp_path / "credentials.json"
    secure_write(path, {"token": "fake"})
    assert path.stat().st_mode & 0o777 == 0o600
    os.chmod(path, 0o644)
    with pytest.raises(GatewayError, match="0600"):
        read_private(path)


async def test_pair_and_resume_execute_over_real_websocket(local_engine):
    engine, ref = local_engine
    done = asyncio.Event()
    seen = []
    command = order(ref)

    async def platform_handler(websocket):
        auth = json.loads(await websocket.recv())
        if auth["type"] == "pair":
            assert auth["code"] == "test-code"
            await websocket.send(json.dumps({"type": "paired", "gateway_id": "device-1", "device_token": "fake-token", "owner": {"id": 1}, "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}))
            assert json.loads(await websocket.recv())["type"] == "pair_ack"
            await websocket.send(json.dumps({"type": "ready", "session_id": "pair", "last_event_seq": 0}))
            return
        assert auth["device_token"] == "fake-token"
        await websocket.send(json.dumps({"type": "ready", "session_id": "resume", "lease_seconds": 60, "last_event_seq": 0}))
        sent = False
        async for raw in websocket:
            message = json.loads(raw)
            if message["type"] == "heartbeat":
                await websocket.send(json.dumps({"type": "heartbeat_ack"}))
            if message["type"] == "event":
                seen.append(message)
                await websocket.send(json.dumps({"type": "event_ack", "seq": message["seq"]}))
                if message["event_type"] == "account_snapshot" and not sent:
                    await websocket.send(json.dumps(command))
                    sent = True
                if message["event_type"] == "command_result" and message["payload"]["status"] == "filled":
                    done.set()

    async with serve(platform_handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        engine.settings.data["url"] = f"ws://127.0.0.1:{port}/connect"
        engine.settings.save()
        paired = await pair(engine.settings, "test-code")
        assert paired["gateway_id"] == "device-1"
        client = GatewayClient(engine.settings, engine.store, engine)
        task = asyncio.create_task(client.session())
        try:
            await asyncio.wait_for(done.wait(), 5)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        assert not engine.connected
    assert [m["seq"] for m in seen] == sorted(m["seq"] for m in seen)
    assert len(engine.broker.data["orders"]) == 1


async def test_revoked_token_stops_reconnect(tmp_path):
    async def revoked_handler(websocket):
        await websocket.recv()
        await websocket.send(json.dumps({"type": "error", "code": "revoked"}))

    async with serve(revoked_handler, "127.0.0.1", 0) as server:
        settings = Settings(tmp_path)
        settings.data.update(broker="mock", url=f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}/connect")
        settings.save()
        secure_write(settings.credentials_path, {"confirmed": True, "gateway_id": "g", "device_token": "fake", "owner": {"id": 1}, "url": settings.data["url"], "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
        store = Store(tmp_path / "ledger.db")
        client = GatewayClient(settings, store, ExecutionEngine(settings, store, MockBroker(settings)))
        with pytest.raises(AuthenticationRequired):
            await asyncio.wait_for(client.run(), 2)


async def test_renew_pairing_uses_stable_owner_and_preserves_state(local_engine):
    engine, ref = local_engine
    owner = {"id": 1, "email": "first@example.invalid"}
    gateway_id = "same-device"

    async def renew_handler(websocket):
        await websocket.recv()
        await websocket.send(json.dumps({"type": "paired", "gateway_id": gateway_id, "device_token": "fake-rotated", "owner": owner, "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}))
        try:
            assert json.loads(await websocket.recv())["type"] == "pair_ack"
            await websocket.send(json.dumps({"type": "ready", "last_event_seq": engine.store.last_seq()}))
        except Exception:
            pass  # Rejected owner/device closes without acknowledging or overwriting.

    async with serve(renew_handler, "127.0.0.1", 0) as server:
        engine.settings.data["url"] = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}/connect"
        engine.settings.save()
        await pair(engine.settings, "first-fake-code")
        policies = engine.settings.load()["accounts"]
        engine.store.emit("account_status", {"account_ref": ref, "status": "ready"})
        seq = engine.store.last_seq()
        owner = {"id": 1, "email": "updated@example.invalid"}
        result = await pair(engine.settings, "renew-fake-code")
        assert result["owner"] == owner
        assert engine.store.last_seq() == seq
        assert engine.settings.load()["accounts"] == policies
        saved = read_private(engine.settings.credentials_path)
        owner = {"id": 2}
        with pytest.raises(GatewayError, match="another platform account"):
            await pair(engine.settings, "wrong-owner-code")
        assert read_private(engine.settings.credentials_path) == saved
        owner, gateway_id = {"id": 1}, "different-device"
        with pytest.raises(GatewayError, match="same device"):
            await pair(engine.settings, "wrong-device-code")
        assert read_private(engine.settings.credentials_path) == saved


async def test_windows_rejected_before_initialization_or_secret_io(tmp_path, monkeypatch):
    from broker_gateway import config
    from broker_gateway.cli import build_parser, run_command
    monkeypatch.setattr(config, "sys", SimpleNamespace(platform="win32"))
    directory = tmp_path / "never-created"
    args = build_parser().parse_args(["--state-dir", str(directory), "init"])
    with pytest.raises(GatewayError, match="Windows 尚不支持"):
        await run_command(args)
    with pytest.raises(GatewayError, match="Windows 尚不支持"):
        secure_write(directory / "credentials.json", {"device_token": "fake-never-written"})
    with pytest.raises(GatewayError, match="Windows 尚不支持"):
        read_private(directory / "credentials.json")
    assert not directory.exists()


@pytest.mark.parametrize("statuses", [(502, 500, 503, 504), (302,), (307,), (401,), (403,), (404,), (501,)])
async def test_handshake_retry_policy(local_engine, monkeypatch, statuses):
    from unittest.mock import AsyncMock, Mock
    from broker_gateway import client

    engine, _ = local_engine
    paths, messages = [], []
    backoff = AsyncMock()
    # Replace only the client's sleep. Leave the real loopback server and timeouts intact.
    clock = Mock(wraps=asyncio, sleep=backoff, TimeoutError=asyncio.TimeoutError)
    monkeypatch.setattr(client, "asyncio", clock)

    def handshake_response(connection, request):
        paths.append(request.path)
        if len(paths) <= len(statuses):
            status = statuses[len(paths) - 1]
            response = connection.respond(status, "unavailable")
            if 300 <= status < 400:
                response.headers["Location"] = "/elsewhere"
            return response

    async def resume_after_outage(websocket):
        messages.append(json.loads(await websocket.recv())["type"])
        await websocket.send(json.dumps({"type": "error", "code": "revoked"}))

    async with serve(resume_after_outage, "127.0.0.1", 0, process_request=handshake_response) as server:
        url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}/connect"
        engine.settings.data["url"] = url
        engine.settings.save()
        secure_write(engine.settings.credentials_path, {
            "confirmed": True, "gateway_id": "g", "device_token": "fake", "url": url,
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        })
        gateway = GatewayClient(engine.settings, engine.store, engine)
        if statuses[0] == 502:
            with pytest.raises(AuthenticationRequired):
                await asyncio.wait_for(gateway.run(), 4)
            assert paths == ["/connect"] * 5 and messages == ["resume"]
            assert [int(call.args[0]) for call in backoff.await_args_list] == [1, 2, 4, 8]
        else:
            with pytest.raises(GatewayError, match=f"HTTP {statuses[0]}"):
                await asyncio.wait_for(gateway.run(), 4)
            assert paths == ["/connect"] and not messages
            backoff.assert_not_awaited()
        assert not engine.connected and not engine.synced
        assert not engine.broker.data["orders"]
