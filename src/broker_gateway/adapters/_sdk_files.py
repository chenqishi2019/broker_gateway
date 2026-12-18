"""Inspect explicitly selected public vendor files without loading or unpacking them."""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path


def file_status(path: Path, size: int, sha256: str) -> str:
    try:
        entry = path.lstat()
        if (not stat.S_ISREG(entry.st_mode)
                or getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            return "unreadable"
        flags = os.O_BINARY if os.name == "nt" else os.O_NONBLOCK | os.O_NOFOLLOW
        fd = os.open(path, os.O_RDONLY | flags)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if not os.path.samestat(info, entry) or not stat.S_ISREG(info.st_mode) or info.st_size != size:
                return "mismatch"
            digest = hashlib.sha256()
            remaining = size
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    return "mismatch"
                digest.update(chunk)
                remaining -= len(chunk)
            if stream.read(1) or digest.hexdigest() != sha256:
                return "mismatch"
            final = path.lstat()
            if (not os.path.samestat(info, final) or not stat.S_ISREG(final.st_mode)
                    or final.st_size != size or final.st_mtime_ns != info.st_mtime_ns
                    or getattr(final, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                return "mismatch"
            return "verified"
    except FileNotFoundError:
        return "missing"
    except (OSError, ValueError):
        return "unreadable"
