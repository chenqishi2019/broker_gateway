"""Local-only inspection of Eastmoney's public SDK and Windows terminal packages."""
from __future__ import annotations

import os
import platform
import sys
from pathlib import Path

from ._sdk_files import file_status

# Verified against the issuer's download catalogue. See docs/EMT.md.
_SDK_PACKAGES = {
    "EMT_API_Python_V2.27.0.zip": (3751055, "1168a4519a18c99e8bc782ee17cacbee03bd562ae6787d11cc3ea183683a9021"),
    "EMT_API_CPP_V2.27.0.zip": (5306545, "80b3fb5d29cc918d67f18f3b75ce43e4b772280b494bda5bb15110a155fd2877"),
}
_INSTALLER = (114090448, "041a60aa11f63eae4909b956de414bc25b082eb178110d0f42740fe260703c2f")


def emt_preflight(sdk_dir: str | Path | None = None) -> dict:
    """Check downloaded archives without extracting the SDK or running its demos."""
    if sdk_dir is None:
        sdk_dir = os.environ.get("EMT_SDK_DIR")
    packages = {}
    blockers = []
    if sdk_dir:
        for name, fingerprint in _SDK_PACKAGES.items():
            packages[name] = file_status(Path(sdk_dir) / name, *fingerprint)
            if packages[name] not in {"verified", "missing"}:
                blockers.append(f"{name} 校验失败，请勿使用该文件。")
    if not packages or all(status == "missing" for status in packages.values()):
        blockers.append("用 EMT_SDK_DIR 指定存放东方财富证券 EMT 2.27.0 原始 Python 或 C++ 压缩包的目录。")
    platform_ok = platform.system() == "Linux" and platform.machine().lower() in {"x86_64", "amd64"} and sys.maxsize > 2**32
    if not platform_ok:
        blockers.append("网关支持的系统中，当前 EMT 交易库需要 Linux x86_64。")
    blockers.append("尚未验证 EMT 仿真测试地址和账户身份。仅校验下载包，不登录、同步或交易。")
    return {
        "broker": "emt",
        "sdk_version": "2.27.0",
        "packages": packages,
        "sdk_ok": "verified" in packages.values(),
        "platform_ok": platform_ok,
        "test_identity_verified": False,
        "ready": False,
        "blockers": blockers,
    }


def emquant_preflight(installer: str | Path | None = None) -> dict:
    """Check an opt-in Windows package without touching the installed terminal."""
    if installer is None:
        installer = os.environ.get("EMQUANT_INSTALLER")
    status = file_status(Path(installer), *_INSTALLER) if installer else "not_configured"
    blockers = []
    if status != "verified":
        blockers.append("用 EMQUANT_INSTALLER 指定东财掘金 3.24.2.1 的官方安装包文件。")
    blockers.append("可先用合成数据自检。核对导出文件需要 Windows 东财掘金独立端。文件不能证明仿真身份，未开放配对、同步和交易。")
    return {
        "broker": "emquant",
        "terminal_version": "3.24.2.1",
        "installer_status": status,
        "offline_demo": "python3 -I -S -B scripts/emquant_probe.py --demo",
        "windows_probe": r"py -3.12 -I -S -B .\scripts\emquant_probe.py",
        "test_identity_verified": False,
        "ready": False,
        "blockers": blockers,
    }
