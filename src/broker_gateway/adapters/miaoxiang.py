"""Offline inspection of Eastmoney Miaoxiang's published simulation bundle."""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path


# Exact public ZIP inspected against the ClawHub file manifest. See docs/Miaoxiang.md.
_VERSION = "1.0.4"
_SIZE = 11689
_SHA256 = "d969d93286a80c4eacd2dae22f03e780e9780b3d7900fbba671ec0ac1125dca5"


def _package_matches(path: Path) -> bool:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != _SIZE:
                return False
            return hashlib.sha256(stream.read(_SIZE + 1)).hexdigest() == _SHA256
    except (OSError, ValueError):
        return False


def miaoxiang_preflight() -> dict:
    """Check local bytes only. Never unpack the ZIP or use a Miaoxiang key."""
    package = os.environ.get("MIAOXIANG_SKILL_ZIP")
    matches = bool(package) and _package_matches(Path(package))
    blockers = [
        f"ClawHub 对妙想 {_VERSION} 的版本安全核验未通过，网关不会执行该技能。",
        "资金、持仓和委托查询无法逐项确认同一组合，切换绑定后可能同步到其他组合。",
        "每 30 秒查询三项，全天约 8,640 次，超过普通版每日 1,000 次和专业版 3,000 次的额度。",
    ]
    if package and not matches:
        blockers.append("本地文件与已检查的妙想版本包不一致或不可读。")
    return {
        "broker": "miaoxiang",
        "sdk_version": _VERSION,
        "sdk_ok": matches,
        "package_status": "matched" if matches else ("mismatch" if package else "not_provided"),
        "security_ok": False,
        "test_identity_verified": False,
        "ready": False,
        "blockers": blockers,
    }
