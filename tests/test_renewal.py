"""Local grant renewal against a synthetic Futu account and isolated files."""
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import httpx
import pytest

from broker_gateway import cli
from broker_gateway.config import Settings, parse_time, read_private, secure_write
from broker_gateway.errors import GatewayError
from test_futu import broker_with_transport, simulation_read_response


ACCOUNT = "12345678901234567"


@pytest.fixture
async def renewal(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("socket.socket.connect", Mock(side_effect=AssertionError("network forbidden")))
    handler = Mock(side_effect=simulation_read_response)
    broker, settings = broker_with_transport(tmp_path, handler, scope="quote:read quote:write")
    settings.save()
    now = datetime.now(timezone.utc)
    secure_write(settings.credentials_path, {
        "owner": {"id": 7}, "gateway_id": "fixture-device", "device_token": "fake-device-token",
        "confirmed": True, "url": settings.data["url"], "expires_at": (now + timedelta(days=20)).isoformat(),
    })
    parser = cli.build_parser()
    try:
        selected = await cli.approve_account(settings, parser.parse_args([
            "select-account", "--account", ACCOUNT,
        ]), broker)
        ref = selected["account_ref"]
        await cli.approve_account(settings, parser.parse_args([
            "authorize", "--run", "test-run", "--account", ref, "--days", "1",
            "--symbols", "SZ.000001,SH.600000", "--max-order", "12345", "--max-daily", "98765",
            "--max-position", "234567", "--enable-trading", "--futu-cn-simulate",
        ]), broker)
        settings.set_policy(ref, dict(settings.policy(ref),
                                      authorization_expires_at=(now - timedelta(hours=1)).isoformat()))
        handler.reset_mock()
        monkeypatch.setattr(cli, "make_broker", Mock(return_value=broker))
        monkeypatch.setattr(sys.stdin, "isatty", Mock(return_value=True))
        monkeypatch.setattr("builtins.input", Mock(return_value="续期"))
        yield settings, ref, handler
        assert all(call.args[0].method == "GET" for call in handler.call_args_list)
    finally:
        await broker.close()


async def _run_renewal(settings, capsys, *extra, output_tty=True):
    args = cli.build_parser().parse_args(["--state-dir", str(settings.directory), "renew", "--days", "7", *extra])
    try:
        with patch.object(sys.stdout, "isatty", return_value=output_tty):
            await cli.run_command(args)
    finally:
        out, err = capsys.readouterr()
        for secret in (ACCOUNT, "fake-device-token", "fake-token", "fake-refresh"):
            assert secret not in out + err
    return out


async def test_expired_grant_renews_only_deadline(renewal, capsys):
    settings, ref, handler = renewal
    original = settings.policy(ref)
    earliest = datetime.now(timezone.utc) + timedelta(days=7)
    await _run_renewal(settings, capsys, "--run", "test-run")
    latest = datetime.now(timezone.utc) + timedelta(days=7)
    updated = settings.policy(ref)
    expires = updated["authorization_expires_at"]
    assert earliest - timedelta(seconds=1) <= parse_time(expires) <= latest
    assert updated == dict(original, authorization_expires_at=expires)
    assert any(call.args[0].url.path.endswith("/accounts") for call in handler.call_args_list)


@pytest.mark.parametrize("mode", ["preview", "cancel", "noninteractive", "redirect"])
async def test_preview_or_no_consent_preserves_grant(renewal, capsys, mode, monkeypatch):
    settings, ref, handler = renewal
    original = settings.policy(ref)
    if mode == "preview":
        monkeypatch.setattr("builtins.input", Mock(side_effect=AssertionError("unexpected prompt")))
        output = await _run_renewal(settings, capsys, "--preview")
        assert ACCOUNT[-4:] in output and "test-run" in output
        assert "富途登录刷新期限" in output
    else:
        if mode == "noninteractive":
            monkeypatch.setattr(sys.stdin, "isatty", Mock(return_value=False))
        elif mode != "redirect":
            monkeypatch.setattr("builtins.input", Mock(return_value=""))
        with pytest.raises(GatewayError):
            await _run_renewal(settings, capsys, output_tty=mode != "redirect")
    handler.assert_not_called()
    assert settings.policy(ref) == original


@pytest.mark.parametrize("case", ["paused", "denied", "wrong_run", "changed_account", "login_failed",
                                  "real", "ambiguous", "missing_cap", "shortening", "scope", "pair_expired"])
async def test_renewal_fails_closed(renewal, capsys, case):
    settings, ref, handler = renewal
    if case == "paused":
        settings.set_policy(ref, dict(settings.policy(ref), execution_enabled=False))
    elif case == "denied":
        settings.set_policy(ref, dict(settings.policy(ref), futu_write_denied=True))
    elif case == "real":
        settings.set_policy(ref, dict(settings.policy(ref), environment="REAL"))
    elif case == "ambiguous":
        settings.set_policy("other", dict(settings.policy(ref), allowed_run_id="second-run"))
    elif case == "missing_cap":
        settings.set_policy(ref, dict(settings.policy(ref), max_daily_notional=None))
    elif case == "shortening":
        later = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
        settings.set_policy(ref, dict(settings.policy(ref), authorization_expires_at=later))
    elif case == "scope":
        secure_write(settings.oauth_path, dict(read_private(settings.oauth_path), scope="trade:read trade:write"))
    elif case == "pair_expired":
        secure_write(settings.credentials_path, dict(read_private(settings.credentials_path), expires_at="2001-01-01T00:00:00Z"))
    elif case == "changed_account":
        handler.side_effect = [httpx.Response(200, json={
            "ret_code": 0, "data": {"accounts": [{"account_id": "77777777777774567", "market_id": 3}]},
        })]
    elif case == "login_failed":
        handler.side_effect = [httpx.Response(401)]
    original = settings.policy(ref)
    run = "wrong-run" if case == "wrong_run" else "test-run"
    with pytest.raises(GatewayError):
        if case == "ambiguous":
            await _run_renewal(settings, capsys)
        else:
            await _run_renewal(settings, capsys, "--run", run)
    assert settings.policy(ref) == original


@pytest.mark.parametrize("change", ["pause", "limit", "device"])
async def test_renewal_respects_concurrent_changes(renewal, capsys, change):
    settings, ref, handler = renewal
    original = settings.policy(ref)
    expected = dict(original)
    if change == "pause":
        expected["execution_enabled"] = False
    elif change == "limit":
        expected["max_order_notional"] = "10"

    def change_during_lookup(request):
        other = Settings(settings.directory)
        if change == "device":
            pairing = read_private(other.credentials_path)
            secure_write(other.credentials_path, dict(pairing, gateway_id="another-device"))
        else:
            other.set_policy(ref, expected)
        return simulation_read_response(request)

    handler.side_effect = change_during_lookup
    with pytest.raises(GatewayError):
        await _run_renewal(settings, capsys)
    assert handler.called
    assert settings.policy(ref) == expected
