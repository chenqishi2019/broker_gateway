from datetime import datetime, timedelta, timezone

import pytest

from broker_gateway import cli
from broker_gateway.config import parse_time, read_private, secure_write
from broker_gateway.errors import GatewayError
from broker_gateway.term_change import apply_term, preview_term
from test_auto_renew import gateway
from test_renewal import ACCOUNT, renewal


async def test_local_confirmation(gateway):
    client, ref, handler, _ = gateway
    settings = client.settings
    initial = settings.policy(ref)
    original = dict(initial, authorization_expires_at=(datetime.now(timezone.utc) + timedelta(days=9)).isoformat())
    settings.set_policy(ref, original)
    for mode in ("auto", "off", "auto"):
        before = settings.load()
        proposal = preview_term(settings, "test-run", mode, None)
        assert ACCOUNT not in repr(proposal) and "fake-device-token" not in repr(proposal)
        assert proposal.suffix == ACCOUNT[-4:] and proposal.symbols == 2
        assert settings.load() == before
        await apply_term(settings, proposal, cli.make_broker)
        assert (ref in settings.load()["auto_renew"]) == (mode == "auto")
        assert settings.policy(ref) == original
    handler.assert_not_called()
    proposal = preview_term(settings, "test-run", "fixed", 3)
    await apply_term(settings, proposal, cli.make_broker)
    updated = settings.policy(ref)
    expiry = updated["authorization_expires_at"]
    assert timedelta(days=2, hours=23) < parse_time(expiry) - datetime.now(timezone.utc) <= timedelta(days=3)
    assert updated == dict(original, authorization_expires_at=expiry)
    assert ref not in settings.load()["auto_renew"]


@pytest.mark.parametrize("change", ["device", "limits", "off"])
async def test_reject_changed_preview(gateway, change):
    client, ref, handler, _ = gateway
    settings = client.settings
    proposal = preview_term(settings, "test-run", "auto", None)
    if change == "device":
        secure_write(settings.credentials_path, dict(read_private(settings.credentials_path), gateway_id="changed"))
    elif change == "limits":
        settings.set_policy(ref, dict(settings.policy(ref), max_order_notional="345"))
    else:
        await apply_term(settings, proposal, cli.make_broker)
    before = settings.load()
    with pytest.raises(GatewayError):
        await apply_term(settings, proposal, cli.make_broker)
    assert settings.load() == before
    handler.assert_not_called()


@pytest.mark.parametrize("run,mode,days", [
    ("other", "auto", None), ("test-run", "fixed", 31), ("test-run", "fixed", True),
    ("test-run", "auto", 7), ("test-run", "other", None), ("test-run", "off", None),
])
def test_reject_invalid_preview(gateway, run, mode, days):
    client, ref, handler, _ = gateway
    with pytest.raises(GatewayError):
        preview_term(client.settings, run, mode, days)
    handler.assert_not_called()
