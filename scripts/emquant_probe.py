"""Run with Python 3.10+ and -I -S -B. No SDK, gateway service or login required."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import getpass
import json
import os
from pathlib import Path
import sys
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from broker_gateway.adapters.emquant_demo import demo_snapshot
from broker_gateway.adapters.emquant_files import _local_path, inspect_exports
from broker_gateway.adapters.emt import emquant_preflight
from broker_gateway.errors import GatewayError

_STATES = {1: "已报", 2: "部分成交", 3: "全部成交", 5: "已撤", 8: "已拒绝", 10: "待报", 12: "已过期"}
_USAGE = "emquant_probe.py [--demo | --installer | --details | --help]"


def _select(installer: bool) -> Path:
    title = "选择东财掘金独立端安装包" if installer else "选择东财掘金仿真账户的文件单输出子目录"
    if os.name == "nt":
        try:
            import tkinter
            from tkinter import filedialog
        except ImportError:
            pass
        else:
            try:
                window = tkinter.Tk()
                window.withdraw()
                try:
                    selected = (filedialog.askopenfilename(parent=window, title=title) if installer
                                else filedialog.askdirectory(parent=window, title=title, mustexist=True))
                finally:
                    window.destroy()
                if not selected:
                    raise GatewayError("已取消选择。")
                return Path(selected)
            except tkinter.TclError:
                pass
    if not sys.stdin.isatty():
        raise GatewayError("请本人在本机交互终端选择路径。无需向助手发送路径或文件。")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        raw = getpass.getpass(title + "（输入绝对路径，输入时隐藏）> ")
    if not raw:
        raise GatewayError("已取消选择。")
    return Path(raw)


def _summary(snapshot: dict, details: bool) -> dict:
    summary = {
        "positions": len(snapshot["positions"]),
        "orders": len(snapshot["orders"]),
        "order_states": dict(Counter(_STATES[row["status"]] for row in snapshot["orders"])),
        "fills": len(snapshot["executions"]),
        "cancel_rejections": len(snapshot["cancel_rejections"]),
    }
    if details:
        display = {
            "positions": ("symbol", "volume", "volume_today", "available_now", "vwap", "market_value"),
            "orders": ("symbol", "order_business", "status", "price", "volume", "filled_volume",
                       "filled_vwap", "filled_amount"),
            "executions": ("symbol", "order_business", "price", "volume", "amount"),
        }
        summary["cash"] = {k: snapshot["cash"][k] for k in ("available", "balance", "order_frozen", "nav")}
        for table, keys in display.items():
            rows = [{key: record[key] for key in keys} for record in snapshot[table]]
            for row in rows:
                if "order_business" in row:
                    row["side"] = "买入" if row.pop("order_business") == 1 else "卖出"
                if "status" in row:
                    row["status"] = _STATES[row["status"]]
            summary[table + "_detail"] = rows
    return summary


def probe(mode: str) -> dict:
    if mode == "--demo":
        partial, canceled = demo_snapshot()
        return {
            "source": "synthetic",
            "notice": "合成演练通过。委托 200 股，成交 100 股，撤单确认后释放 1000 元，保留已成交的 100 股。未连接券商或提交委托。",
            "before_cancel": _summary(partial, True),
            "after_cancel": _summary(canceled, True),
        }
    path = _select(mode == "--installer")
    if mode == "--installer":
        _local_path(path)
        result = emquant_preflight(path)
        return {"source": "installer", "installer_status": result["installer_status"],
                "pinned_version": result["terminal_version"],
                "notice": "仅核对已记录版本的安装包大小和 SHA-256，不启动安装程序。"}
    snapshot, oldest, newest = inspect_exports(path)
    times = [datetime.fromtimestamp(t / 1e9, timezone.utc).astimezone().isoformat(timespec="seconds")
             for t in (oldest, newest)]
    return {
        "source": "local_exports",
        "notice": "仅核对两次读取一致的本地文件。修改时间不代表账户在线或数据仍有效。",
        "file_modified_range": times,
        **_summary(snapshot, mode == "--details"),
    }


def main(argv: list[str]) -> int:
    utf8_console = sys.stdout.isatty() and (sys.stdout.encoding or "").lower() in ("utf-8", "utf8")
    if argv == ["--help"]:
        print(_USAGE)
        if utf8_console:
            print("默认选择单个账户输出目录。--demo 合成演练，--installer 核验安装包，--details 本机查看明细。")
        else:
            print("Select an export folder, run a synthetic demo, verify an installer or view local details.")
        return 0
    if len(argv) > 1 or (argv and argv[0] not in ("--demo", "--details", "--installer")):
        print(_USAGE, file=sys.stderr)
        return 2
    if argv == ["--details"] and not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("明细只能在本人交互终端查看，禁止重定向。", file=sys.stderr)
        return 2
    report = dict(broker="emquant", local_checks_ok=False, account_checked=False,
                  simulation_verified=False, connected=False, execution_enabled=False)
    try:
        report.update(probe(argv[0] if argv else ""))
        report["local_checks_ok"] = report.get("installer_status", "verified") == "verified"
    except GatewayError as exc:
        report["error"] = str(exc)
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning, OSError, ValueError, OverflowError):
        report["error"] = "选择已取消或本机文件不可读。请确认本机交互终端、目录和文件权限。"
    print(json.dumps(report, ensure_ascii=not utf8_console, indent=2))
    return 0 if report["local_checks_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
