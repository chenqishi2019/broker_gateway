import json
import time

import httpx
import pytest

from broker_gateway.adapters.futu import FutuBroker
from broker_gateway.config import Settings, read_private, secure_write
from broker_gateway.errors import UnknownOrder


def broker_with_transport(tmp_path, handler):
    settings = Settings(tmp_path)
    secure_write(settings.oauth_path, {"client_id": "fake-client", "access_token": "fake-token", "expires_at": time.time() + 7200, "refresh_token": "fake-refresh", "refresh_expires_at": time.time() + 86400})
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return FutuBroker(settings, client), settings


async def test_documented_simulation_endpoints_and_cash(tmp_path):
    paths = []

    def futu_handler(request):
        paths.append(request.url.path)
        assert request.headers["Authorization"] == "Bearer fake-token"
        if request.url.path.endswith("/accounts"):
            data = {"accounts": [{"account_id": "12345678901234567", "market_id": 3}]}
        elif request.url.path.endswith("/cash-info"):
            data = {"balance": "1000", "hold": "100", "max_power_long": "2000", "total_asset": "1500"}
        elif request.url.path.endswith("/positions"):
            assert request.url.params["market"] == "3"
            data = {"positions": [{"symbol": "000001", "qty": "100", "qty_avbl": "0", "cost_price": "5", "mv": "500"}]}
        else:
            data = {"orders": []}
        return httpx.Response(200, json={"ret_code": 0, "data": data})

    broker, settings = broker_with_transport(tmp_path, futu_handler)
    account = (await broker.list_accounts())[0]
    snapshot = await broker.snapshot(account)
    assert snapshot["cash"] == "900"
    assert snapshot["positions"][0]["stock_id"] == "000001.XSHE"
    assert snapshot["positions"][0]["available_qty"] == "0"
    assert all("/sim-trade/" in path for path in paths)
    await broker.close()


async def test_futu_submission_uses_strings_and_never_real_path(tmp_path):
    seen = []

    def futu_handler(request):
        seen.append(request)
        return httpx.Response(200, json={"ret_code": 0, "data": {"order_id": "99999999999999999"}})

    broker, _ = broker_with_transport(tmp_path, futu_handler)
    result = await broker.place_order({"market": "CN", "broker_account_id": "123"}, {"symbol": "000001.XSHE", "side": "BUY", "quantity": "100", "limit_price": "10.00"}, "id-1")
    body = json.loads(seen[0].content)
    assert body == {"market": 3, "symbol": "SZ.000001", "order_type": 1, "order_side": 1, "qty": "100", "price": "10.00", "text": "bgw:id-1"}
    assert seen[0].url.path == "/api/v1.0/sim-trade/123/orders"
    assert result["status"] == "accepted"
    await broker.close()


async def test_ambiguous_http_result_is_unknown(tmp_path):
    def error_handler(request):
        return httpx.Response(500)

    broker, _ = broker_with_transport(tmp_path, error_handler)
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
    await broker.close()
