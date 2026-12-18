"""Simulated responses only. No credentials or network are needed."""
import json
from types import SimpleNamespace as Row
from unittest.mock import Mock

import pytest

from broker_gateway.adapters import tiger
from broker_gateway.config import account_reference, secure_write
from broker_gateway.errors import AuthenticationRequired, BrokerRejected, GatewayError


ACCOUNT = "20000000000000001"
POLICY = {"account_ref": account_reference("tiger", ACCOUNT), "broker_account_id": ACCOUNT,
          "broker": "tiger", "market": "CN", "environment": "SIMULATE", "execution_enabled": False}
CONFIG = {"paper_account": ACCOUNT, "tiger_id": "offline", "private_key": "private-placeholder"}
OAUTH = {"paper_account": ACCOUNT, "auth": "oauth2"}


@pytest.fixture
def paper(tmp_path, monkeypatch):
    broker = tiger.TigerBroker(Row(directory=tmp_path))
    secure_write(broker.path, CONFIG)
    client = Mock()
    client.get_managed_accounts.return_value = [Row(account=ACCOUNT, account_type="PAPER")]
    funds = Row(currency="CNH", cash_balance=2500, cash_available_for_trade=1500)
    client.get_prime_assets.return_value = Row(
        account=ACCOUNT, segments={"S": Row(currency_assets={"CNH": funds}, buying_power=8000)})
    contract = Row(market="CN", currency="CNH", sec_type="STK", symbol="000001")
    client.get_positions.return_value = [
        Row(account=ACCOUNT, contract=contract, position_qty=300.0, salable_qty=100,
            average_cost=9.5, market_value=3000)]
    client.get_open_orders.return_value = [
        Row(account=ACCOUNT, contract=contract, action="BUY", order_type="LMT", quantity=200,
            filled=100, filled_scale=0, quantity_scale=0, avg_fill_price=9.9, limit_price=10,
            id=1005, status=Row(name="PENDING_CANCEL"))]
    monkeypatch.setattr(tiger, "_client", Mock(return_value=client))
    return broker, client


async def test_read_only_snapshot(paper):
    broker, client = paper
    account, = await broker.list_accounts()
    assert account["account_ref"] == POLICY["account_ref"]
    snapshot = await broker.snapshot(POLICY)
    assert (snapshot["cash"], snapshot["cash_balance"], snapshot["frozen_cash"]) == ("1500", "2500", "1000")
    assert snapshot["positions"] == [{"stock_id": "000001.XSHE", "symbol": "000001", "qty": "300",
                                      "available_qty": "100", "avg_cost": "9.5", "market_value": "3000"}]
    assert snapshot["orders"] == await broker.list_orders(POLICY) == [
        {"order_id": "1005", "symbol": "000001", "qty": "200", "side": 1, "status": 3,
         "cum_qty": "100", "avg_fill_price": "9.9", "price": "10"}]
    assert "private-placeholder" not in json.dumps(snapshot)
    assert client.get_managed_accounts.call_count == 3
    client.get_managed_accounts.assert_called_with(account=ACCOUNT)
    client.get_positions.assert_called_with(account=ACCOUNT, market="CN", sec_type="STK", currency="CNH")
    client.get_open_orders.assert_called_with(account=ACCOUNT, market="CN", sec_type="STK")
    client.get_prime_assets.assert_called_with(account=ACCOUNT)


@pytest.mark.parametrize("profiles", [
    [], [("20000000000000002", "PAPER")], [(ACCOUNT, "STANDARD")], [(ACCOUNT, None)],
    [(ACCOUNT, "PAPER"), (ACCOUNT, "PAPER")], [(ACCOUNT, "PAPER"), (ACCOUNT, "GLOBAL")],
])
async def test_requires_unique_paper(paper, profiles):
    broker, client = paper
    client.get_managed_accounts.return_value = [Row(account=a, account_type=t) for a, t in profiles]
    with pytest.raises(AuthenticationRequired):
        await broker.snapshot(POLICY)
    client.get_prime_assets.assert_not_called()
    client.get_open_orders.assert_not_called()


async def test_oauth_rejects_extra_profiles(paper):
    broker, client = paper
    client.get_managed_accounts.return_value.append(Row(account="87654321", account_type="STANDARD"))
    account, = await broker.list_accounts()
    assert account["broker_account_id"] == ACCOUNT
    secure_write(broker.path, OAUTH)
    with pytest.raises(AuthenticationRequired):
        await broker.snapshot(POLICY)
    client.get_prime_assets.assert_not_called()
    client.get_positions.assert_not_called()
    client.get_open_orders.assert_not_called()


async def test_no_mutations_or_history(paper):
    broker, client = paper
    callback = Mock()
    with pytest.raises(BrokerRejected):
        await broker.place_order(POLICY, {}, "unused", callback)
    with pytest.raises(BrokerRejected):
        await broker.cancel_order(POLICY, "123", callback)
    callback.assert_not_called()
    with pytest.raises(GatewayError):
        await broker.list_orders(POLICY, "2026-01-01T00:00:00Z")
    for change in ({"market": "US"}, {"broker": "futu"}, {"environment": "REAL"},
                   {"account_ref": "wrong"}, {"broker_account_id": "wrong"}, {"execution_enabled": True}):
        with pytest.raises(AuthenticationRequired):
            await broker.snapshot({**POLICY, **change})
    assert not client.mock_calls


@pytest.mark.parametrize("case", ["funds", "market", "sellable", "price", "scale", "changed", "order_account"])
async def test_rejects_invalid_snapshots(paper, case):
    broker, client = paper
    order = client.get_open_orders.return_value[0]
    position = client.get_positions.return_value[0]
    if case == "funds":
        client.get_prime_assets.return_value.segments["S"].currency_assets["CNH"].cash_balance = float("inf")
    elif case == "market":
        position.contract.market = "HK"
    elif case == "sellable":
        position.salable_qty = 301
    elif case == "price":
        order.avg_fill_price = 0
    elif case == "scale":
        order.quantity_scale = 1
    elif case == "changed":
        client.get_positions.side_effect = [[position], []]
    elif case == "order_account":
        order.account = "wrong"
    with pytest.raises(GatewayError):
        await broker.snapshot(POLICY)


async def test_local_config_and_redaction(paper):
    broker, client = paper
    broker.path.chmod(0o644)
    with pytest.raises(GatewayError, match="0600"):
        await broker.list_accounts()
    for invalid in (dict(CONFIG, paper_account="12345678"), dict(CONFIG, auth="oauth2"),
                    dict(OAUTH, token="token-placeholder"), dict(OAUTH, auth="unknown")):
        secure_write(broker.path, invalid)
        with pytest.raises(AuthenticationRequired):
            await broker.list_accounts()
    client.get_managed_accounts.assert_not_called()
    secure_write(broker.path, CONFIG)
    client.get_managed_accounts.side_effect = RuntimeError("private-placeholder")
    with pytest.raises(GatewayError) as error:
        await broker.list_accounts()
    assert "private-placeholder" not in str(error.value)


async def test_sdk_version_mismatch(tmp_path, monkeypatch):
    broker = tiger.TigerBroker(Row(directory=tmp_path))
    secure_write(broker.path, CONFIG)
    for name in list(tiger.os.environ):
        if name.startswith("TIGEROPEN_"):
            monkeypatch.delenv(name)
    monkeypatch.setattr(tiger, "version", Mock(return_value="3.9.6"))
    with pytest.raises(GatewayError, match="3.9.5"):
        await broker.list_accounts()


@pytest.fixture
def sdk(tmp_path, monkeypatch):
    broker = tiger.TigerBroker(Row(directory=tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("socket.socket.connect", Mock(side_effect=AssertionError("network forbidden")))
    for name in list(tiger.os.environ):
        if name.startswith("TIGEROPEN_"):
            monkeypatch.delenv(name)
    pytest.importorskip("tigeropen")
    monkeypatch.setattr("tigeropen.tiger_open_config.get_mac_address", Mock(return_value="00:00:00:00:00:00"))
    monkeypatch.setattr("tigeropen.tiger_open_client.sign_with_rsa", Mock(return_value="offline-signature"))
    secure_write(broker.path, dict(CONFIG, token="token-placeholder"))
    (tmp_path / "tiger_openapi_config.properties").write_text("server_url=https://example.invalid")
    accounts = {"items": [{"account": ACCOUNT, "accountType": "PAPER"}]}
    cash = {"currency": "CNH", "cashBalance": 5000, "cashAvailableForTrade": 4000}
    assets = {"accountId": ACCOUNT, "segments": [{"category": "S", "currencyAssets": [cash]}]}
    contract = dict(symbol="600000", market="CN", currency="CNH", secType="STK", account=ACCOUNT)
    positions = {"items": [dict(contract, positionQty=500, salableQty=200, averageCost=10, marketValue=5000)]}
    orders = {"items": [dict(contract, action="SELL", orderType="LMT", id=5234, totalQuantity=200,
                             filledQuantity=100, avgFillPrice=11, limitPrice=11, status="Submitted")]}
    responses = [json.dumps({"code": 0, "data": row}).encode() for row in
                 (accounts, assets, positions, orders, assets, positions)]
    post = Mock(side_effect=responses)
    monkeypatch.setattr("tigeropen.tiger_open_client.do_post", post)
    return broker, post, responses


@pytest.mark.parametrize("oauth", [False, True])
async def test_sdk_offline(sdk, monkeypatch, caplog, oauth):
    broker, post, _ = sdk
    if oauth:
        from tigeropen.auth.oauth2 import OAuth2Authentication
        secure_write(broker.path, OAUTH)
        session = Mock()
        session.get_access_token.return_value = "oauth-placeholder"
        auth = Mock(return_value=OAuth2Authentication(session))
        monkeypatch.setattr("broker_gateway.tiger_oauth.authentication", auth)
    monkeypatch.setenv("TIGEROPEN_SERVER_URL", "https://example.invalid")
    with pytest.raises(GatewayError, match="isolated"):
        await broker.list_accounts()
    monkeypatch.delenv("TIGEROPEN_SERVER_URL")
    caplog.set_level("DEBUG")
    snapshot = await broker.snapshot(POLICY)
    assert post.call_count == 6
    assert all(call.args[0] == "https://openapi.tigerfintech.com/gateway" for call in post.call_args_list)
    requests = [call.args[3] for call in post.call_args_list]
    if oauth:
        auth.assert_called_once_with(broker.path.parent)
        assert all(call.args[2]["Authorization"] == "Bearer oauth-placeholder" for call in post.call_args_list)
        assert all(not (req.keys() & {"sign", "sign_type", "tiger_id"}) for req in requests)
        assert "oauth-placeholder" not in caplog.text + json.dumps(snapshot)
    else:
        assert all(req["sign"] == "offline-signature" for req in requests)
    assert [r["method"] for r in requests] == [
        "accounts", "prime_assets", "positions", "active_orders", "prime_assets", "positions"]
    for request in requests:
        payload = json.loads(request["biz_content"])
        assert payload["account"] == ACCOUNT
        if request["method"] in ("positions", "active_orders"):
            assert payload["market"] == "CN" and payload["sec_type"] == "STK"
    assert ACCOUNT not in caplog.text and "offline-signature" not in caplog.text
    assert snapshot["cash"] == "4000"
    assert snapshot["positions"][0]["stock_id"] == "600000.XSHG"
    assert snapshot["orders"][0]["side"] == 2
    assert snapshot["orders"][0]["status"] == 3


async def test_sdk_oauth_failure(sdk, monkeypatch, caplog):
    from tigeropen.auth.oauth2 import OAuth2Authentication

    broker, post, _ = sdk
    secure_write(broker.path, OAUTH)
    caplog.set_level("DEBUG")
    session = Mock()
    session.get_access_token.side_effect = RuntimeError("oauth-placeholder")
    auth = Mock(return_value=OAuth2Authentication(session))
    monkeypatch.setattr("broker_gateway.tiger_oauth.authentication", auth)
    sign = Mock()
    monkeypatch.setattr("tigeropen.tiger_open_client.sign_with_rsa", sign)
    with pytest.raises(GatewayError) as caught:
        await broker.snapshot(POLICY)
    session.get_access_token.assert_called_once_with()
    sign.assert_not_called()
    post.assert_not_called()
    assert "oauth-placeholder" not in str(caught.value) + caplog.text


@pytest.mark.parametrize("index, response", [
    (0, {"code": 0, "data": {}}),
    (2, {"code": 0}),
    (2, {"code": 0, "data": {"items": None}}),
    (3, {"code": 0, "data": {}}),
    (3, {"code": 0, "data": {"items": {}}}),
    (3, {"code": 0, "data": {"items": [], "nextPageToken": "more"}}),
    (5, {"code": 0, "data": json.dumps({"items": [], "nextPageToken": "more"})}),
    (5, {"code": -1, "data": {"items": []}}),
])
async def test_sdk_invalid_lists(sdk, index, response):
    broker, post, responses = sdk
    responses[index] = json.dumps(response).encode()
    post.side_effect = responses
    with pytest.raises(GatewayError, match="Tiger (response|query)"):
        await broker.snapshot(POLICY)
    assert post.call_count == index + 1


async def test_sdk_explicit_empty_and_secrets(sdk, caplog):
    broker, post, responses = sdk
    caplog.set_level("DEBUG")
    responses[2] = responses[5] = b'{"code":0,"data":{"items":[]}}'
    responses[3] = json.dumps({"code": 0, "data": json.dumps({"items": [], "nextPageToken": ""})}).encode()
    post.side_effect = responses
    snapshot = await broker.snapshot(POLICY)
    assert snapshot["positions"] == snapshot["orders"] == []
    post.side_effect = RuntimeError("token-placeholder private-placeholder")
    with pytest.raises(GatewayError) as caught:
        await broker.list_accounts()
    assert "placeholder" not in str(caught.value) + caplog.text + json.dumps(snapshot)
