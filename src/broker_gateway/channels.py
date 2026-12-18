"""Local channel inventory. No account files, SDK imports or broker connections."""
from __future__ import annotations

import platform
import sys
from importlib.metadata import PackageNotFoundError, version

from .errors import GatewayError

EXECUTION_BROKERS = ("futu", "mock", "tiger_paper")
SYNC_BROKERS = (*EXECUTION_BROKERS, "tiger", "gmtrade")
CHANNELS = {
    "futu": ("富途沪深模拟", "simulation", "README.md"),
    "tiger": ("老虎证券模拟", "read_only", "docs/Tiger.md"),
    "tiger_paper": ("老虎证券沪深模拟交易（待账户验证）", "simulation", "docs/Tiger.md"),
    "gmtrade": ("掘金线上仿真", "read_only", "docs/Gmtrade.md"),
    "huatai": ("华泰证券 QMT", "diagnostics", "docs/Huatai.md"),
    "boci": ("中银证券 QMT", "diagnostics", "docs/BOC.md"),
    "xtp": ("中泰证券 XTP", "diagnostics", "docs/XTP.md"),
    "emt": ("东方财富证券 EMT", "diagnostics", "docs/EMT.md"),
    "emquant": ("东财掘金独立端", "diagnostics", "docs/Emquant.md"),
    "miaoxiang": ("东方财富妙想模拟组合", "diagnostics", "docs/Miaoxiang.md"),
    "supermind": ("同花顺 SuperMind", "diagnostics", "docs/SuperMind.md"),
    "longbridge": ("长桥模拟", "diagnostics", "docs/Channels.md"),
    "mock": ("本地软件测试", "local_test", "README.md"),
}


def channel_report(broker: str | None = None) -> list[dict]:
    """Report available code paths and unmet prerequisites, without logging in."""
    if broker is not None and broker not in CHANNELS:
        raise GatewayError("unsupported broker")
    reports = []
    for key in ([broker] if broker else CHANNELS):
        name, mode, guide = CHANNELS[key]
        item = {"broker": key, "name": name, "mode": mode, "guide": guide,
                "account_checked": False, "blockers": []}
        if key == "xtp":
            from .adapters.xtp import xtp_preflight
            item.update(xtp_preflight())
        elif key == "gmtrade" and broker == key:
            from .adapters.gmtrade import gmtrade_preflight
            item.update(gmtrade_preflight())
        elif key in ("tiger", "tiger_paper", "gmtrade"):
            package, required = ("gmtrade", "3.0.6") if key == "gmtrade" else ("tigeropen", "3.9.5")
            if key == "gmtrade" and not (sys.platform == "linux" and platform.machine() == "x86_64"
                                         and sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 10)):
                item["blockers"].append("需要 Linux x86_64 和 CPython 3.10。")
            try:
                item["sdk_version"] = version(package)
            except PackageNotFoundError:
                item["sdk_version"] = None
            if item["sdk_version"] != required:
                item["blockers"].append(f"需在独立虚拟环境安装 {package}=={required}。")
        elif key in ("emt", "emquant"):
            from .adapters.emt import emt_preflight, emquant_preflight
            item.update(emt_preflight() if key == "emt" else emquant_preflight())
        elif key == "miaoxiang":
            from .adapters.miaoxiang import miaoxiang_preflight
            item.update(miaoxiang_preflight())
        elif key == "supermind":
            try:
                item["sdk_version"] = version("supermind")
            except PackageNotFoundError:
                item["sdk_version"] = None
            item["blockers"].append("有 macOS SDK，仍需核验终端外访问仿真账户的权限与接口。")
        elif key in ("huatai", "boci"):
            item["windows_probe"] = rf'py -3.12 -I -S -B .\scripts\qmt_probe.py {key} "D:\QMT模拟" "D:\xtquant"'
            item["blockers"].append("依赖 Windows 终端，当前 macOS/Linux 网关无法直连 MiniQMT。")
            item["blockers"].append("需确认模拟账号与 XtQuant 权限。" if key == "huatai"
                                    else "需确认中银可开通支持外部 API 的独立模拟账户。")
        elif key == "longbridge":
            item["blockers"].append("未确认模拟账户支持本平台的沪深股票池。")
        reports.append(item)
    return reports
