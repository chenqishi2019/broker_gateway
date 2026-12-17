"""Offline checks for Zhongtai XTP Standard. No broker login or SDK loading."""
from __future__ import annotations

import os
import platform
import sys
from pathlib import Path

from ._sdk_files import file_status


# ztsec/xtp_api_python v2.2.50.8, commit 78cc395. Reproduction steps in docs/XTP.md.
_SDK_VERSION = "2.2.50.8"
_LINUX_BIN = Path("bin/Linux/centos7+python3.9")
_LIBRARIES = {
    "libxtptraderapi.so": (2330024, "f6d4b688c10306e1699330892c4275c8f8cb36fda541c8ced28fd23713f364ee"),
    "vnxtptrader.so": (1077392, "f8cad3012a1b14aca9c770bd555613369af0772e81d0072792e6b8ebd42f5de8"),
}


def xtp_preflight(sdk_dir: str | Path | None = None) -> dict:
    """Compare local files and runtime against the pinned XTP Linux Python release."""
    if sdk_dir is None:
        sdk_dir = os.environ.get("XTP_SDK_DIR")
    blockers = []
    libraries = {}
    if sdk_dir:
        directory = Path(sdk_dir)
        try:
            if (directory / _LINUX_BIN).is_dir():
                directory /= _LINUX_BIN
        except (OSError, ValueError):
            # file_status will report inaccessible paths without leaking their names.
            pass
        for name, (size, digest) in _LIBRARIES.items():
            libraries[name] = file_status(directory / name, size, digest)
            if libraries[name] != "verified":
                blockers.append(f"{name} 未通过 XTP {_SDK_VERSION} 官方包文件校验。")
    else:
        blockers.append("请用 XTP_SDK_DIR 指定中泰 XTP 标准版 Python SDK 目录。")

    system, machine = platform.system(), platform.machine()
    platform_ok = system == "Linux" and machine.lower() in {"x86_64", "amd64"} and sys.maxsize > 2**32
    python_ok = sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 9)
    if not platform_ok:
        blockers.append("网关支持的系统中，XTP 标准版预编译 Python 包仅适配 Linux x86_64。")
    if not python_ok:
        blockers.append("官方预编译包依赖 CPython 3.9 和 Boost 1.80，需与网关的 Python 3.10+ 环境隔离。")
    blockers.append("尚未核验中泰测试交易地址和账户身份。本次仅检查本地文件和环境，不能同步或交易。")
    return {
        "broker": "xtp",
        "sdk_version": _SDK_VERSION,
        "libraries": libraries,
        "sdk_ok": bool(libraries) and all(status == "verified" for status in libraries.values()),
        "platform": f"{system} {machine}",
        "platform_ok": platform_ok,
        "python": f"{sys.implementation.name} {platform.python_version()}",
        "python_ok": python_ok,
        "test_identity_verified": False,
        "ready": False,
        "blockers": blockers,
    }
