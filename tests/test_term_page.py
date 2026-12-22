"""Loopback confirmation with a synthetic grant, no access to broker services."""
import re
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from broker_gateway import term_page
from broker_gateway.config import Settings, account_reference, secure_write


_AUTO = "/term?run=fixture-run&mode=auto"
_ID = "12345678901234567"
_REF = account_reference("futu", _ID)


@pytest.fixture
def local_page(tmp_path):
    settings = Settings(tmp_path)
    expiry = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    secure_write(settings.credentials_path, {
        "owner": {"id": 7}, "gateway_id": "fixture-device", "device_token": "private-device-token",
        "confirmed": True, "url": settings.data["url"], "expires_at": expiry,
    })
    settings.set_policy(_REF, {
        "allowed_run_id": "fixture-run", "execution_enabled": True, "broker_account_id": _ID,
        "account_ref": _REF, "broker": "futu", "environment": "SIMULATE", "market": "CN",
        "binding_epoch": 2, "allowed_symbols": ["SZ.000001", "SH.600000"], "lot_size": 100, "tick_size": "0.01",
        "max_order_notional": "12345", "max_daily_notional": "98765", "max_position_notional": "234567",
        "authorization_expires_at": expiry,
    })
    broker = Mock(side_effect=AssertionError("broker must not be called"))
    with term_page.serve_terms(settings, broker, port=0) as port:
        assert port
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
            yield client, settings
    broker.assert_not_called()


def _confirm(client, preview, headers=None, extra=""):
    token = re.search(r'name="nonce" value="([A-Za-z0-9_-]+)"', preview.text)[1]
    return client.post("/term/confirm", content=f"nonce={token}{extra}", headers={
        "Origin": str(client.base_url), "Content-Type": "application/x-www-form-urlencoded",
        **(headers or {}),
    })


def test_auto_and_off_require_confirmation(local_page, capsys):
    client, settings = local_page
    original = settings.load()
    page = client.get(_AUTO, headers={"Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "cross-site"})
    assert page.status_code == 200
    assert settings.load() == original
    assert all(s in page.text for s in ("尾号 4567", "fixture-run", "2 只", "12345", "98765",
                                       "234567", "本期至", "确认开启长期自动续期"))
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
    assert "default-src 'none'" in page.headers["Content-Security-Policy"]
    assert page.headers["Cache-Control"] == "no-store"
    assert "Access-Control-Allow-Origin" not in page.headers
    assert "HttpOnly" in page.headers["Set-Cookie"] and "SameSite=Strict" in page.headers["Set-Cookie"]
    ok = _confirm(client, page)
    assert ok.status_code == 200 and "已开启长期自动续期" in ok.text
    assert settings.load()["auto_renew"][_REF]["run"] == "fixture-run"
    assert settings.policy(_REF) == original["accounts"][_REF]
    assert _confirm(client, page).status_code == 403
    off = client.get("/term?run=fixture-run&mode=off")
    assert "确认停止自动续期" in off.text
    assert settings.load()["auto_renew"][_REF]
    assert "已停止自动续期" in _confirm(client, off).text
    assert not settings.load()["auto_renew"]
    assert settings.policy(_REF) == original["accounts"][_REF]
    out, err = capsys.readouterr()
    for private in (_ID, _REF, "private-device-token", "fixture-device", "SZ.000001"):
        assert private not in page.text + ok.text + off.text + out + err
    assert "fixture-run" not in out + err


def test_only_the_previewed_term_can_change(local_page, monkeypatch):
    client, _ = local_page
    update = AsyncMock()
    monkeypatch.setattr(term_page, "apply_term", update)
    page = client.get("/term?run=fixture-run&mode=fixed&days=30")
    assert "确认改为从现在起 30 天" in page.text
    assert _confirm(client, page, extra="&days=1").status_code == 403
    update.assert_not_called()
    assert _confirm(client, page).status_code == 200
    update.assert_awaited_once()
    preview = update.await_args.args[1]
    assert (preview.run, preview.mode, preview.days) == ("fixture-run", "fixed", 30)


def test_invalid_or_unowned_preview(local_page):
    client, settings = local_page
    before = settings.load()
    for query in ("run=other&mode=auto", "run=fixture-run&mode=off", "run=fixture-run&mode=invalid",
                  "run=fixture-run&mode=auto&mode=off", "run=fixture-run&mode=auto&days=2",
                  "run=fixture-run&mode=fixed&days=0", "run=fixture-run&mode=fixed&days=31",
                  "run=fixture-run&mode=fixed&days=1.1", "run=fixture-run&mode=fixed",
                  "run=fixture-run&mode=auto&redirect=attacker", "run=%3Cscript%3E&mode=auto"):
        page = client.get("/term?" + query)
        assert 400 <= page.status_code < 500
        assert "Set-Cookie" not in page.headers
        assert "4567" not in page.text and "<script>" not in page.text
    assert settings.load() == before


def test_reject_foreign_or_malformed_request(local_page):
    client, settings = local_page
    original = settings.load()
    assert client.get(_AUTO, headers={"Host": "attacker.invalid"}).status_code == 403
    assert client.get(_AUTO, headers={"Sec-Fetch-Dest": "iframe"}).status_code == 403
    page = client.get(_AUTO)
    for headers in ({"Host": "attacker.invalid"}, {"Origin": "https://attacker.invalid"}, {"Origin": "null"},
                    {"Sec-Fetch-Site": "cross-site"}, {"Content-Type": "text/plain"}, {"Cookie": "gateway_term=x"}):
        assert _confirm(client, page, headers=headers).status_code == 403
    client.cookies.clear()
    assert _confirm(client, page).status_code == 403
    assert client.post("/term/confirm", data={"nonce": "bogus"}).status_code == 403
    assert _confirm(client, client.get(_AUTO), extra="x" * 120).status_code == 403
    assert settings.load() == original


def test_expired_evicted_and_revalidated(local_page, monkeypatch):
    client, settings = local_page
    with monkeypatch.context() as m:
        m.setattr(term_page, "_TTL", 0)
        expired = client.get(_AUTO)
        assert _confirm(client, expired, {"Cookie": expired.headers["Set-Cookie"].split(";")[0]}).status_code == 403
    monkeypatch.setattr(term_page, "_MAX_PREVIEWS", 1)
    first = client.get(_AUTO)
    second = client.get(_AUTO)
    assert _confirm(client, first, {"Cookie": first.headers["Set-Cookie"].split(";")[0]}).status_code == 403
    settings.set_policy(_REF, dict(settings.policy(_REF), max_order_notional="20000"))
    assert _confirm(client, second).status_code == 409
    assert not settings.load().get("auto_renew")


def test_occupied_port(local_page, capsys):
    client, settings = local_page
    with term_page.serve_terms(settings, Mock(), port=client.base_url.port) as duplicate:
        assert duplicate is None
        assert "期限确认页不可用" in capsys.readouterr().err
        assert client.get(_AUTO).status_code == 200


def test_no_error_disclosure(local_page, monkeypatch, capsys):
    client, _ = local_page
    update = AsyncMock(side_effect=RuntimeError("private-exception"))
    monkeypatch.setattr(term_page, "apply_term", update)
    page = client.get(_AUTO)
    failure = _confirm(client, page)
    assert failure.status_code == 409
    assert _confirm(client, page).status_code == 403
    update.assert_awaited_once()
    out, err = capsys.readouterr()
    assert "private-exception" not in failure.text + out + err
