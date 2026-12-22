"""Opt-in local extension for the exact same Futu mainland simulation grant."""
import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone

from .adapters.futu import FutuBroker
from .config import Settings
from .errors import GatewayError
from .renewal import BEIJING, _binding, _deadline, _pairing


def _identity(device: dict) -> dict:
    return {"url": device["url"], "gateway_id": device["gateway_id"], "owner_id": device["owner"]["id"]}


def _fingerprint(policy: dict) -> str:
    data = json.dumps(policy, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def public_renewal(settings: Settings, ref: str, policy: dict, snapshot: dict) -> dict:
    """Display only the enrollment matching this read, never the private rule."""
    off = {"auto_renew": False, "auto_renew_until": None}
    run = policy.get("allowed_run_id")
    if (not run or policy.get("account_ref") != ref or snapshot.get("market_id") != 3
            or any(snapshot.get(key) != policy.get(key) for key in (
                "account_ref", "broker_account_id", "broker", "environment", "market"))):
        return off
    try:
        # _binding reloads the selected grant and its rule from one local file.
        if _binding(settings, run) != policy:
            return off
        rules = settings.data.get("auto_renew", {})
        rule = rules.get(ref) if isinstance(rules, dict) else None
        if (not isinstance(rule, dict) or rule.get("run") != run
                or rule.get("grant") != _fingerprint(policy)):
            return off
        now = datetime.now(timezone.utc)
        if rule.get("device") != _identity(_pairing(settings, now)):
            return off
        until = _deadline(rule["until"]) if "until" in rule else None
        if until and until <= max(now, _deadline(policy.get("authorization_expires_at"))):
            return off
        return {"auto_renew": True, "auto_renew_until": until.isoformat() if until else None}
    except (GatewayError, OSError, ValueError, TypeError, KeyError):
        return off


def configure(settings: Settings, args, *, candidate=None, previous=None) -> None:
    disable = candidate is None and args.disable
    if not args.run.strip() or (disable and args.until is not None):
        raise GatewayError("需要指定原运行编号。只有开启时才可设置截止日。")
    with settings.policy_lock:
        data = settings.load()
        if disable:
            rules = data.get("auto_renew", {})
            for ref, rule in list(rules.items()):
                if rule.get("run") == args.run:
                    del rules[ref]
                    settings.save()
                    print("已关闭自动续期。原授权到期时间不变。如需立即停单，请使用 pause。")
                    return
            raise GatewayError("该运行未设置自动续期，请核对运行编号。")

        if candidate is not None:
            current = data.get("accounts", {}).get(candidate["account_ref"])
            if (not current or current != previous
                    or any(current.get(k) != candidate[k] for k in (
                        "broker", "broker_account_id", "account_ref", "environment", "market"))):
                raise GatewayError("请先核对本机已选的原富途沪深模拟账户。")
        policy = _binding(settings, args.run, candidate=candidate)
        now = datetime.now(timezone.utc)
        expiry = _deadline(policy.get("authorization_expires_at"))
        if expiry <= now:
            raise GatewayError("当前本机授权已到期，不能打开自动续期。")
        device = _pairing(settings, now)
        rule = {"run": args.run, "device": _identity(device), "grant": _fingerprint(policy)}
        if args.until is not None:
            try:
                end = datetime.combine(date.fromisoformat(args.until), time.max, BEIJING)
            except ValueError:
                raise GatewayError("自动续期截止日应为 YYYY-MM-DD。") from None
            if end <= expiry:
                raise GatewayError("自动续期截止日须晚于现有授权到期时间。")
            rule["until"] = end.isoformat()
        if candidate is not None:
            settings.data["accounts"][policy["account_ref"]] = policy
        settings.data.setdefault("auto_renew", {})[policy["account_ref"]] = rule
        settings.save()
    if candidate is not None:
        return
    limit = f"至北京时间 {args.until} 当天结束" if args.until else "直至关闭或暂停"
    print(f"已开启富途沪深模拟自动续期，{limit}。到期前一天自动延长 7 天，原范围和限额不变。")


def extend_if_due(engine, ref: str, snapshot: dict, credentials: dict) -> bool:
    """Called only by the periodic sync after a fresh broker read and reconciliation."""
    settings = engine.settings
    if (not isinstance(engine.broker, FutuBroker)
            or snapshot.get("status") not in ("ready", "auth_required")
            or not settings.data.get("auto_renew", {}).get(ref)):
        return False

    with settings.policy_lock:
        rule = settings.load().get("auto_renew", {}).get(ref)
        if not isinstance(rule, dict) or rule.get("run") != snapshot.get("allowed_run_id"):
            return False
        policy = settings.data["accounts"].get(ref)
        if not policy or rule.get("grant") != _fingerprint(policy):
            return False
        now = datetime.now(timezone.utc)
        expiry = _deadline(policy["authorization_expires_at"])
        if expiry > now + timedelta(days=1):
            return False
        until = max(expiry, now) + timedelta(days=7)
        if "until" in rule:
            until = min(until, _deadline(rule["until"]))
        if until <= max(expiry, now):
            return False

        # An expired local grant also yields auth_required. It is renewable
        # only after rechecking the actual broker identity and login mode.
        engine.require_connected(ref, require_synced=False)
        device = _pairing(settings, now)
        if (credentials != device
                or not now - timedelta(seconds=60) <= _deadline(snapshot.get("as_of")) <= now + timedelta(seconds=30)
                or _identity(device) != rule.get("device")
                or _binding(settings, rule["run"]) != policy
                or snapshot.get("market_id") != 3
                or any(snapshot.get(k) != policy[k] for k in (
                    "account_ref", "broker_account_id", "broker", "environment", "market", "binding_epoch"))
                or snapshot.get("policy", {}).get("authorization_expires_at") != policy["authorization_expires_at"]
                or (snapshot["status"] == "auth_required" and expiry > now)):
            return False
        if policy.get("futu_cn_simulate") is True:
            if not engine.broker.oauth.quote_only_login():
                return False
        else:
            scopes = engine.broker.oauth.trade_permissions()
            if policy.get("futu_cn_simulate") or not (scopes["trade_read"] and scopes["trade_write"]):
                return False

        renewed = dict(policy, authorization_expires_at=until.isoformat())
        settings.data["accounts"][ref] = renewed
        if "until" in rule and until == _deadline(rule["until"]):
            del settings.data["auto_renew"][ref]
        else:
            settings.data["auto_renew"][ref]["grant"] = _fingerprint(renewed)
        settings.save()
    print(f"富途沪深模拟交易授权已自动续至北京时间 {until.astimezone(BEIJING):%Y-%m-%d %H:%M:%S}。", flush=True)
    return True
