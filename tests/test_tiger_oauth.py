"""Pinned Tiger SDK with an in-memory issuer, fake loopback and no network."""
import base64
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from broker_gateway import tiger_oauth
from broker_gateway.errors import AuthenticationRequired

pytest.importorskip("tigeropen")
from tigeropen.auth.authentication import RequestAuthContext
from tigeropen.auth.oauth2 import session_manager

ISSUER = "https://openapi-oauth2.tigerfintech.com"
READ = "api.basic:read api.trade:read api.account:read"
WRITE = READ + " api.trade:write"


@pytest.fixture
def server(monkeypatch):
    fake = SimpleNamespace(
        metadata={"issuer": ISSUER, "scopes_supported": WRITE.split(),
                  "token_endpoint": ISSUER + "/oauth2/token",
                  "authorization_endpoint": ISSUER + "/oauth2/authorize",
                  "registration_endpoint": ISSUER + "/oauth2/register"},
        token={"access_token": "private-access", "refresh_token": "private-refresh",
               "token_type": "Bearer", "scope": READ, "expires_in": 3600},
        forms=[], urls=[], state=None, status=200,
    )

    def browser(url):
        fake.urls.append(url)
        fake.query = parse_qs(urlsplit(url).query)
        return True

    def callback(timeout):
        return {"code": "private-code", "state": fake.state or fake.query["state"][0]}

    def exchange(url, **kwargs):
        assert url == ISSUER + "/oauth2/token"
        assert kwargs["follow_redirects"] is False
        fake.forms.append(kwargs["data"])
        return httpx.Response(fake.status, json=fake.token)

    fake.register = Mock(return_value={"client_id": "offline-client"})
    receiver = Mock(redirect_uri="http://127.0.0.1:10001/callback", wait_for_callback=callback)
    monkeypatch.setattr(session_manager, "LoopbackReceiver", Mock(return_value=receiver))
    monkeypatch.setattr(session_manager.http_utils, "get_json", Mock(return_value=fake.metadata))
    monkeypatch.setattr(session_manager.http_utils, "post_json", fake.register)
    monkeypatch.setattr(tiger_oauth.httpx, "post", exchange)
    monkeypatch.setattr(tiger_oauth.webbrowser, "open", browser)
    return fake


def test_paper_grant_isolated(tmp_path, server):
    with pytest.raises(AuthenticationRequired):
        tiger_oauth.login(tmp_path, paper_trading=True)
    server.token.update(scope=WRITE, expires_in=30)
    tiger_oauth.login(tmp_path, paper_trading=True)
    assert set(server.query["scope"][0].split()) == set(WRITE.split())
    assert (tmp_path / "tiger-oauth-paper" / "tokens").is_dir()
    with pytest.raises(AuthenticationRequired):
        tiger_oauth.authentication(tmp_path)
    server.token.update(scope=READ, expires_in=3600)
    with pytest.raises(AuthenticationRequired):
        tiger_oauth.authentication(tmp_path, paper_trading=True).apply(RequestAuthContext({}))


def test_pkce_and_refresh(tmp_path, server, capsys):
    server.token["expires_in"] = 30
    tiger_oauth.login(tmp_path)
    assert server.register.call_args.args[0] == ISSUER + "/oauth2/register"
    assert server.register.call_args.args[1]["redirect_uris"] == ["http://127.0.0.1/callback"]
    assert set(server.query["scope"][0].split()) == set(READ.split())
    assert server.query["code_challenge_method"] == ["S256"]
    digest = hashlib.sha256(server.forms[0]["code_verifier"].encode()).digest()
    assert server.query["code_challenge"] == [base64.urlsafe_b64encode(digest).decode().rstrip("=")]
    assert server.forms[0]["redirect_uri"] == server.query["redirect_uri"][0]
    private = tmp_path / "tiger-oauth"
    assert all(p.stat().st_mode & 0o077 == 0 for p in private.rglob("*"))
    server.token.update(access_token="private-second", expires_in=3600)
    auth = tiger_oauth.authentication(tmp_path)
    context = RequestAuthContext({})
    attempt = auth.apply(context)
    assert context.authorization_header == "Bearer private-second"
    assert server.forms[1]["grant_type"] == "refresh_token"
    assert server.forms[1]["refresh_token"] == "private-refresh"
    server.token.update(access_token="private-third")
    assert auth.on_unauthorized(attempt, 401).authorization_header == "Bearer private-third"
    tiger_oauth.authentication(tmp_path).apply(context)
    assert context.authorization_header == "Bearer private-third"
    assert len(server.urls) == 1
    assert not capsys.readouterr().out


@pytest.mark.parametrize("scope", [None, "", WRITE, "api.basic:read"])
@pytest.mark.parametrize("flow", ["login", "expiry", "401"])
def test_refuse_scope(tmp_path, server, scope, flow, caplog, capsys):
    if flow != "login":
        server.token["expires_in"] = 60 if flow == "expiry" else 3600
        tiger_oauth.login(tmp_path)
    server.token["access_token"] = "private-invalid"
    if scope is None:
        server.token.pop("scope")
    else:
        server.token["scope"] = scope
    context = RequestAuthContext({})
    if flow == "login":
        with pytest.raises(AuthenticationRequired):
            tiger_oauth.login(tmp_path)
        with pytest.raises(AuthenticationRequired):
            tiger_oauth.authentication(tmp_path)
    elif flow == "expiry":
        with pytest.raises(AuthenticationRequired):
            tiger_oauth.authentication(tmp_path).apply(context)
        assert context.authorization_header is None
    else:
        auth = tiger_oauth.authentication(tmp_path)
        assert not auth.on_unauthorized(auth.apply(context), 401).should_retry
    assert len(server.forms) == (1 if flow == "login" else 2)
    assert all("private-invalid" not in p.read_text() for p in tmp_path.rglob("*.json"))
    assert "private-" not in caplog.text + str(capsys.readouterr())


@pytest.mark.parametrize("case", ["issuer", "url", "env", "directory", "permissions", "scope", "client"])
def test_isolated_credentials(tmp_path, server, monkeypatch, case):
    if case in ("issuer", "url", "env", "directory"):
        if case == "issuer":
            server.metadata["issuer"] = "https://wrong.invalid"
        elif case == "url":
            server.metadata["token_endpoint"] = "https://wrong.invalid/token"
        elif case == "env":
            monkeypatch.setenv("TIGEROPEN_HOME", str(tmp_path))
        else:
            (tmp_path / "tiger-oauth").symlink_to(tmp_path)
        with pytest.raises(AuthenticationRequired):
            tiger_oauth.login(tmp_path)
        assert not server.urls and not server.forms
        server.register.assert_not_called()
        return
    tiger_oauth.login(tmp_path)
    path, = (tmp_path / "tiger-oauth" / "tokens").glob("*.json")
    if case == "permissions":
        path.chmod(0o644)
    else:
        data = json.loads(path.read_text())
        if case == "client":
            data["client_id"] = "wrong-client"
        else:
            data["scope"] = WRITE
        path.write_text(json.dumps(data))
    with pytest.raises(AuthenticationRequired):
        tiger_oauth.authentication(tmp_path)
    assert len(server.urls) == len(server.forms) == 1


@pytest.mark.parametrize("case", ["state", "browser", "redirect"])
def test_failed_callback(tmp_path, server, case, monkeypatch, caplog, capsys):
    if case == "state":
        server.state = "mismatch"
    elif case == "browser":
        monkeypatch.setattr(tiger_oauth.webbrowser, "open", Mock(return_value=False))
    else:
        server.status = 307
    with pytest.raises(AuthenticationRequired) as exc:
        tiger_oauth.login(tmp_path)
    assert len(server.forms) == (1 if case == "redirect" else 0)
    assert not list((tmp_path / "tiger-oauth" / "tokens").glob("*.json"))
    assert "private-" not in str(exc.value) + caplog.text + str(capsys.readouterr())
