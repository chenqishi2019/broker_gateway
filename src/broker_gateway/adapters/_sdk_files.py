"""Inspect explicitly selected public vendor files without loading or unpacking them."""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path


def file_status(path: Path, size: int, sha256: str) -> str:
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return "unreadable"
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size != size:
                return "mismatch"
            digest = hashlib.sha256()
            remaining = size
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    return "mismatch"
                digest.update(chunk)
                remaining -= len(chunk)
            return "verified" if not stream.read(1) and digest.hexdigest() == sha256 else "mismatch"
    except FileNotFoundError:
        return "missing"
    except (OSError, ValueError):
        return "unreadable"
