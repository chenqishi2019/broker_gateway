"""One local preview and conditional update of an existing simulation grant."""
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import SimpleNamespace

from .auto_renew import configure
from .config import Settings
from .errors import GatewayError
from .renewal import BEIJING, _binding, _deadline, _pairing, set_fixed_term


@dataclass(frozen=True)
class TermPreview:
    run: str
    mode: str
    days: int | None
    suffix: str
    symbols: int
    order_limit: str
    daily_limit: str
    position_limit: str
    expires: str
    renewing: bool
    # In memory only. Never serialize these fields to the browser.
    policy: dict = field(repr=False)
    rule: dict | None = field(repr=False)
    device: dict = field(repr=False)


def preview_term(settings: Settings, run: str, mode: str, days: int | None) -> TermPreview:
    if (not isinstance(run, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", run)
            or mode not in ("auto", "off", "fixed")
            or (mode == "fixed" and (type(days) is not int or not 1 <= days <= 30))
            or (mode != "fixed" and days is not None)):
        raise GatewayError("无效的期限。")
    local = Settings(settings.directory)
    now = datetime.now(timezone.utc)
    policy = _binding(local, run)
    device = _pairing(local, now)
    expires = _deadline(policy.get("authorization_expires_at"))
    rule = local.data.get("auto_renew", {}).get(policy["account_ref"])
    if (expires <= now or (mode == "off" and not rule)
            or (rule is not None and (not isinstance(rule, dict) or rule.get("run") != run))):
        raise GatewayError("请在原网关核对授权状态。")
    number = policy["broker_account_id"]
    return TermPreview(
        run, mode, days, number[-4:] if len(number) > 4 else "****",
        len(policy["allowed_symbols"]), str(policy["max_order_notional"]),
        str(policy["max_daily_notional"]), str(policy["max_position_notional"]),
        expires.astimezone(BEIJING).strftime("%Y-%m-%d %H:%M:%S"), bool(rule),
        policy, rule, device,
    )


async def apply_term(settings: Settings, preview: TermPreview, make_broker) -> None:
    local = Settings(settings.directory)
    with local.policy_lock:
        if preview_term(local, preview.run, preview.mode, preview.days) != preview:
            raise GatewayError("原授权已变化，请返回实盘重新选择。")
        if preview.mode in ("auto", "off"):
            configure(local, SimpleNamespace(run=preview.run, disable=preview.mode == "off", until=None))
            return
    # The fixed-term path rechecks all three values under the lock after broker I/O.
    await set_fixed_term(local, preview.run, preview.days, preview.policy, preview.rule, preview.device, make_broker)
