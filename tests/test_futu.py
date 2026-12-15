import json
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, Mock

import httpx
import pytest

from broker_gateway.adapters.futu import FutuBroker
from broker_gateway.cli import approve_account, build_parser, doctor
from broker_gateway.config import Settings, read_private, secure_write
from broker_gateway.errors import AuthenticationRequired, UnknownOrder
from broker_gateway.execution import ExecutionEngine
from broker_gateway.store import Store


def broker_with_transport(tmp_path, handler, *, scope="trade:read"):
    settings = Settings(tmp_path)
    secure_write(settings.oauth_path, {"client_id": "fake-client", "access_token": "fake-token", "expires_at": time.time() + 7200,
                                      "refresh_token": "fake-refresh", "refresh_expires_at": time.time() + 86400, "scope": scope})
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return FutuBroker(settings, client), settings


def simulation_read_response(request):
    assert request.method == "GET" and request.url.path.startswith("/api/v1.0/sim-trade/")
    assert request.headers["Authorization"] == "Bearer fake-token"
    if request.url.path.endswith("/accounts"):
        data = {"accounts": [{"account_id": "12345678901234567", "market_id": 3}]}
    elif request.url.path.endswith("/cash-info"):
        data = {"balance": "1000", "hold": "100", "max_power_long": "2000", "total_asset": "1500"}
    elif request.url.path.endswith("/positions"):
        assert request.url.params["market"] == "3"
        data = {"positions": [{"symbol": "000001", "qty": "100", "qty_avbl": "0", "cost_price": "5", "mv": "500"}]}
    else:
        assert request.url.path.endswith("/orders")
        data = {"orders": []}
    return httpx.Response(200, json={"ret_code": 0, "data": data})


async def test_documented_simulation_endpoints_and_cash(tmp_path):
    broker, _ = broker_with_transport(tmp_path, simulation_read_response)
    account = (await broker.list_accounts())[0]
    snapshot = await broker.snapshot(account)
    assert snapshot["cash"] == "900"
    assert snapshot["positions"][0]["stock_id"] == "000001.XSHE"
    assert snapshot["positions"][0]["available_qty"] == "0"
    await broker.close()


async def test_futu_submission_uses_strings_and_never_real_path(tmp_path):
    seen = []

    def futu_handler(request):
        seen.append(request)
        return httpx.Response(200, json={"ret_code": 0, "data": {"order_id": "99999999999999999"}})

    broker, _ = broker_with_transport(tmp_path, futu_handler, scope="trade:read trade:write")
    result = await broker.place_order({"market": "CN", "broker_account_id": "123"}, {"symbol": "000001.XSHE", "side": "BUY", "quantity": "100", "limit_price": "10.00"}, "id-1")
    body = json.loads(seen[0].content)
    assert body == {"market": 3, "symbol": "SZ.000001", "order_type": 1, "order_side": 1, "qty": "100", "price": "10.00", "text": "bgw:id-1"}
    assert seen[0].url.path == "/api/v1.0/sim-trade/123/orders"
    assert result["status"] == "accepted"
    await broker.close()


async def test_ambiguous_http_result_is_unknown(tmp_path):
    def error_handler(request):
        return httpx.Response(500)

    broker, _ = broker_with_transport(tmp_path, error_handler, scope="trade:read trade:write")
    with pytest.raises(UnknownOrder):
        await broker.place_order({"market": "CN", "broker_account_id": "123"}, {"symbol": "SZ.000001", "side": "BUY", "quantity": "100", "limit_price": "10"}, "id-1")
    await broker.close()


async def test_pkce_refresh_preserves_refresh_expiry(tmp_path):
    def refresh_handler(request):
        assert request.url.path == "/oauth2/token"
        assert b"grant_type=refresh_token" in request.content
        return httpx.Response(200, json={"access_token": "new-fake-token", "expires_in": 7200, "scope": "trade:read"})

    broker, settings = broker_with_transport(tmp_path, refresh_handler)
    before = read_private(settings.oauth_path)
    before["expires_at"] = 0
    secure_write(settings.oauth_path, before)
    assert await broker.oauth.access_token() == "new-fake-token"
    after = read_private(settings.oauth_path)
    assert after["refresh_token"] == before["refresh_token"]
    assert after["refresh_expires_at"] == before["refresh_expires_at"]
    assert broker.oauth.trade_permissions()["trade_write"] is False
    await broker.close()


@pytest.mark.parametrize("scope,read,write,coverage", [
    ("trade:read trade:write_extra accid:123456", True, False, "specified"),
    ("trade:write", False, True, "unspecified"),
    ("trade:read trade:write accid:123456", True, True, "specified"),
    ("quote:read quote:write", False, False, "unspecified"),
    ("trade:read accid:*", True, False, "all_authorized"),
    ("", None, None, "unspecified"),
    (None, None, None, "unspecified"),
])
async def test_doctor_scope_and_local_authorization(tmp_path, monkeypatch, scope, read, write, coverage):
    monkeypatch.setattr("broker_gateway.cli.connect_socket", MagicMock())
    handler = Mock(return_value=httpx.Response(200, json={
        "ret_code": 0, "data": {"accounts": [{"account_id": "123456", "market_id": 3}]},
    }))
    broker, settings = broker_with_transport(tmp_path, handler)
    secure_write(settings.oauth_path, dict(read_private(settings.oauth_path), scope=scope))
    try:
        result = await doctor(settings, broker)
        assert result["broker_auth"] == "ok"
        assert result["broker_scopes"] == {
            "quote_read": scope.startswith("quote:") if scope else None,
            "quote_write": scope.startswith("quote:") if scope else None,
            "trade_read": read, "trade_write": write, "account_scope": coverage,
        }
        assert all(value not in json.dumps(result) for value in ("fake-token", "fake-refresh", "123456", "accid:"))
        parser = build_parser()
        selected = await approve_account(settings, parser.parse_args(["select-account", "--account", "123456"]), broker)
        ref = selected["account_ref"]
        before = settings.policy(ref)
        assert not before["execution_enabled"]
        args = parser.parse_args(["authorize", "--account", ref, "--run", "test-run",
                                  "--symbols", "SH.600000", "--enable-trading"])
        if read and write:
            await approve_account(settings, args, broker)
            assert settings.policy(ref)["execution_enabled"]
        else:
            with pytest.raises(AuthenticationRequired, match="trade:write"):
                await approve_account(settings, args, broker)
            assert settings.policy(ref) == before
        assert all(call.args[0].method == "GET" and call.args[0].url.path == "/api/v1.0/sim-trade/accounts"
                   for call in handler.call_args_list)
    finally:
        await broker.close()


@pytest.mark.parametrize("initial", [False, True])
async def test_new_token_without_scope_does_not_reuse_grant(tmp_path, initial):
    broker, settings = broker_with_transport(tmp_path, Mock())
    try:
        data = dict(read_private(settings.oauth_path), scope="trade:read trade:write")
        secure_write(settings.oauth_path, data)
        await broker.oauth.access_token()
        assert broker.oauth.trade_permissions()["trade_write"] is True
        broker.oauth.save_tokens(data, {"access_token": "other", "refresh_token": "new"}, initial=initial)
        await broker.oauth.access_token()
        assert broker.oauth.trade_permissions()["trade_write"] is None
    finally:
        await broker.close()


@pytest.mark.parametrize("scope", ["trade:read accid:123456", None])
async def test_scope_downgrade_keeps_sync_and_blocks_orders(tmp_path, scope):
    handler = Mock(side_effect=simulation_read_response)
    broker, settings = broker_with_transport(tmp_path, handler, scope="trade:read trade:write")
    try:
        args = build_parser().parse_args(["authorize", "--account", "12345678901234567", "--run", "test-run",
                                          "--symbols", "SZ.000001", "--enable-trading"])
        grant = await approve_account(settings, args, broker)
        ref = grant["account_ref"]
        engine = ExecutionEngine(settings, Store(tmp_path / "ledger.db"), broker)
        engine.enable()
        assert (await engine.snapshot(ref))["status"] == "ready"

        secure_write(settings.oauth_path, dict(read_private(settings.oauth_path), scope=scope))
        snapshot = await engine.snapshot(ref)
        assert snapshot["status"] == "auth_required"
        assert snapshot["cash"] == "900" and snapshot["positions"][0]["qty"] == "100"
        result = await engine.handle({
            "command_id": "cmd-1", "operation": "place_order", "run_id": "test-run",
            "account_ref": ref, "binding_epoch": snapshot["binding_epoch"],
            "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat(),
            "payload": {"symbol": "SZ.000001", "side": "BUY", "quantity": "100", "limit_price": "5"},
        })
        assert result["status"] == "rejected"
        assert all(call.args[0].method == "GET" for call in handler.call_args_list)
        events = engine.store.pending_events()
        snapshots = [e["payload"] for e in events if e["event_type"] == "account_snapshot"]
        assert snapshots[-1]["status"] == "auth_required"
        encoded = json.dumps(events)
        assert all(value not in encoded for value in ("fake-token", "fake-refresh", "accid:", "trade:", "broker_scopes"))
    finally:
        await broker.close()


@pytest.mark.parametrize("operation", ["place_order", "cancel_order"])
async def test_refresh_cannot_forward_mutation_without_write_scope(tmp_path, operation):
    handler = Mock(return_value=httpx.Response(200, json={"access_token": "new-fake-token", "scope": "trade:read"}))
    broker, settings = broker_with_transport(tmp_path, handler, scope="trade:read trade:write")
    try:
        await broker.oauth.access_token()
        secure_write(settings.oauth_path, dict(read_private(settings.oauth_path), expires_at=0))
        account = {"market": "CN", "broker_account_id": "123"}
        with pytest.raises(AuthenticationRequired):
            if operation == "place_order":
                payload = {"symbol": "SZ.000001", "side": "BUY", "quantity": "100", "limit_price": "5"}
                await broker.place_order(account, payload, "id-1")
            else:
                await broker.cancel_order(account, "id-1")
        assert [(c.args[0].method, c.args[0].url.path) for c in handler.call_args_list] == [("POST", "/oauth2/token")]
    finally:
        await broker.close()


async def test_write_without_read_only_permits_cancellation(tmp_path):
    handler = Mock(return_value=httpx.Response(200, json={"ret_code": 0, "data": {"order_id": "987"}}))
    broker, _ = broker_with_transport(tmp_path, handler, scope="trade:write")
    try:
        account = {"market": "CN", "broker_account_id": "123"}
        payload = {"symbol": "SZ.000001", "side": "BUY", "quantity": "100", "limit_price": "5"}
        with pytest.raises(AuthenticationRequired):
            await broker.place_order(account, payload, "id-1")
        result = await broker.cancel_order(account, "987")
        assert result["cancel_requested"] is True
        handler.assert_called_once()
        assert handler.call_args.args[0].url.path == "/api/v1.0/sim-trade/123/orders/987/cancel"
    finally:
        await broker.close()
