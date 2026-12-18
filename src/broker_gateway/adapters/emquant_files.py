"""Bounded, read-only inspection of one explicitly chosen Eastmoney export."""
from __future__ import annotations

import os
from pathlib import Path
import stat
import time

from ..errors import GatewayError
from .emquant_csv import parse_snapshot


_TABLES = ("cash.csv", "position.csv", "order_status.csv", "execution_report.csv")
_MAX_BYTES = 8 * 1024 * 1024


def _local_path(path: Path) -> os.stat_result:
    if not path.is_absolute() or ".." in path.parts or str(path).startswith("//"):
        raise GatewayError("请选择本机磁盘上的绝对路径。")
    if os.name == "nt":
        import ctypes

        if (len(path.drive) != 2 or any(":" in part for part in path.parts[1:])
                or ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3):
            raise GatewayError("请使用 Windows 本机固定磁盘。")
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise GatewayError("请使用原始本地目录，不能使用链接或重解析点。")
    return info


def _read_table(path: Path) -> tuple[bytes, int]:
    entry = _local_path(path)
    if not stat.S_ISREG(entry.st_mode) or entry.st_nlink != 1 or entry.st_size > _MAX_BYTES:
        raise GatewayError(f"{path.name} 需要是本机普通文件，最大 8 MiB。")
    flags = os.O_BINARY if os.name == "nt" else os.O_NONBLOCK | os.O_NOFOLLOW
    with os.fdopen(os.open(path, os.O_RDONLY | flags), "rb") as stream:
        before = os.fstat(stream.fileno())
        if not os.path.samestat(entry, before) or not stat.S_ISREG(before.st_mode):
            raise GatewayError("读取时文件已被替换。")
        data = stream.read(_MAX_BYTES + 1)
        after = os.fstat(stream.fileno())
    if (len(data) > _MAX_BYTES or len(data) != before.st_size or len(data) != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns or not os.path.samestat(after, _local_path(path))):
        raise GatewayError("文件正在刷新，请稍后再试。")
    return data, after.st_mtime_ns


def inspect_exports(directory: Path) -> tuple[dict, int, int]:
    """A stable pair of reads does not establish session liveness or freshness."""
    for attempt in range(3):
        try:
            if not stat.S_ISDIR(_local_path(directory).st_mode) or not directory.name:
                raise GatewayError("请选择文件单输出下的单个账户子目录。")
            first = {name: _read_table(directory / name) for name in _TABLES}
            time.sleep(0.15)
            if any(_read_table(directory / name) != first[name] for name in _TABLES):
                raise GatewayError("文件仍在更新，请稍后再试。")
            snapshot = parse_snapshot({name: pair[0] for name, pair in first.items()}, directory.name)
            times = [pair[1] for pair in first.values()]
            return snapshot, min(times), max(times)
        except FileNotFoundError:
            error = GatewayError("缺少输出文件，请选含资金、持仓、日内委托和执行回报四张 CSV 表的账户子目录。")
        except (OSError, ValueError):
            error = GatewayError("本机文件不可读，请检查目录、权限或文件占用。")
        except GatewayError as exc:
            error = exc
        if attempt < 2:
            time.sleep(0.25)
    raise error from None
