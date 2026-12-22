"""Local permissions, private configuration and strict public transport validation."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import cached_property
from pathlib import Path
from urllib.parse import urlsplit

from .channels import EXECUTION_BROKERS, SYNC_BROKERS
from .errors import GatewayError

DEFAULT_URL = "wss://121.41.55.206/api/gateways/v1/connect"


def ensure_supported_platform() -> None:
    if os.name != "posix" or sys.platform not in ("linux", "darwin"):
        raise GatewayError("当前版本仅支持 Linux/macOS；Windows 尚不支持，未读取或保存配置及凭证")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_time(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise GatewayError("timezone required")
    return result.astimezone(timezone.utc)


def decimal_value(value: object, positive: bool = False) -> Decimal:
    try:
        result = Decimal(str(value))
    except (ValueError, InvalidOperation):
        raise GatewayError("invalid decimal") from None
    if not result.is_finite() or (positive and result <= 0):
        raise GatewayError("invalid decimal")
    return result


def validate_url(value: str) -> str:
    parsed = urlsplit(value)
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise GatewayError("connection URL must contain only scheme, host, port and path")
    loopback = parsed.hostname == "localhost"
    try:
        loopback = loopback or ipaddress.ip_address(parsed.hostname).is_loopback
    except ValueError:
        pass
    if parsed.scheme != "wss" and not (parsed.scheme == "ws" and loopback):
        raise GatewayError("public connections require WSS with certificate verification")
    return value


def secure_write(path: Path, value: dict) -> None:
    ensure_supported_platform()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise GatewayError("refusing symlink configuration")
    os.chmod(path.parent, 0o700)
    fd, name = tempfile.mkstemp(prefix=".gateway-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_private(path: Path) -> dict:
    ensure_supported_platform()
    if not path.exists():
        return {}
    if path.is_symlink():
        raise GatewayError("refusing symlink configuration")
    if path.stat().st_mode & 0o077:
        raise GatewayError(f"private file permissions must be 0600: {path.name}")
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise GatewayError("invalid local configuration")
    return value


def account_reference(broker: str, account_id: str) -> str:
    return hashlib.sha256(f"{broker}:SIMULATE:{account_id}".encode()).hexdigest()[:32]


class Settings:
    def __init__(self, directory: Path):
        ensure_supported_platform()
        self.directory = directory.expanduser().resolve()
        self.path = self.directory / "config.json"
        self.credentials_path = self.directory / "credentials.json"
        self.oauth_path = self.directory / "futu-oauth.json"
        self.data = self.load()

    def load(self) -> dict:
        self.data = read_private(self.path) or {"url": DEFAULT_URL, "name": "my-gateway", "broker": "futu", "accounts": {}}
        validate_url(self.data["url"])
        if self.data.get("broker") not in SYNC_BROKERS:
            raise GatewayError("unsupported broker")
        return self.data

    def save(self) -> None:
        validate_url(self.data["url"])
        secure_write(self.path, self.data)

    def policy(self, account_ref: str) -> dict:
        policy = self.load().get("accounts", {}).get(account_ref)
        if not isinstance(policy, dict):
            raise GatewayError("account has not been selected locally")
        broker = self.data["broker"]
        if policy.get("broker") != broker:
            raise GatewayError("local broker mismatch")
        if broker not in EXECUTION_BROKERS and (
            policy.get("execution_enabled") is not False or policy.get("allowed_run_id") is not None
            or policy.get("environment") != "SIMULATE" or policy.get("market") != "CN"
            or policy.get("account_ref") != account_ref
            or account_reference(broker, policy.get("broker_account_id", "")) != account_ref
        ):
            raise GatewayError("invalid read-only account policy")
        return policy

    @cached_property
    def policy_lock(self):
        # Standalone diagnostics import config without site packages.
        from filelock import FileLock

        # Separate from gateway.lock, which is held for the entire run.
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        return FileLock(self.directory / "policy.lock", mode=0o600)

    def set_policy(self, account_ref: str, value: dict) -> None:
        with self.policy_lock:
            self.load()
            # Never transfer automatic approval across an explicit permission change.
            self.data.get("auto_renew", {}).pop(account_ref, None)
            self.data.setdefault("accounts", {})[account_ref] = value
            self.save()
