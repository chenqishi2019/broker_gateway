"""Standalone offline MiniQMT evidence check. Never import or launch XtQuant."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import sysconfig


BROKERS = ("huatai", "boci")
# Raw file sizes and SHA-256 from the vendor's xtquant_250807.rar, see docs/QMT.md.
COMMON = {
    "__init__.py": (880, "0e5121708f727b5aad8651980a3a75c821914bb7026a669c85f5b345ead84fdd"),
    "xtconstant.py": (34056, "f3b1dad9f6775cc28fc41675938b1dbb31c77ef91b8dabe809794a60c47d65df"),
    "xttrader.py": (76564, "d142d76c8cd14e0a0d147df32bd998bcea9b201cd5ef2469de005138c1203247"),
    "xttype.py": (16540, "e270fde8fa95cbd95596e135d03f2e3dcf73ad4eb53f3fa0d5a61b25f3482fce"),
    "xtbson/__init__.py": (135, "cbc022c8746ac887873be171c050a6e35e53d1af97ba39f2188f9439651a3dcd"),
    "xtbson/bson37/__init__.py": (47926, "e5db90708600ab3e4602b54da1ddc3f5d2fa0b9371b25c82274993196bc8d8b5"),
}
CLIENT = {
    "310": (2807808, "f11ddc4bec5e860aedbaa679ea7b9a69dce03723dd0f9af22845ef1bc828791c"),
    "311": (2816000, "752dfb99d0e12ad8b09a5d181662da0763d474cc2ffe53457ecbe50d1e7155b6"),
    "312": (2814976, "3fb72001cb961c9fec076d3f3e2dcbc7e7d99232eabbc9c008a9d78418e1e4aa"),
}


def _inspect(path: Path, *, directory: bool = False, fingerprint: tuple[int, str] | None = None) -> str:
    """Check metadata only unless the caller pins an SDK file's size and digest."""
    if not path.is_absolute() or ".." in path.parts:
        return "unsafe_path"
    try:
        if os.name == "nt":
            import ctypes

            # GetDriveTypeW accepts a drive root with a trailing backslash.
            if len(path.drive) != 2 or any(":" in item for item in path.parts[1:]):
                return "unsafe_path"
            if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3:  # DRIVE_FIXED
                return "unsafe_path"
        for component in (*reversed(path.parents), path):
            entry = component.lstat()
            if stat.S_ISLNK(entry.st_mode) or (
                getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                return "unsafe_path"
        if directory:
            return "present" if stat.S_ISDIR(entry.st_mode) else "wrong_type"
        if not stat.S_ISREG(entry.st_mode):
            return "wrong_type"
        if fingerprint is None:
            return "present"
        size, expected = fingerprint
        if entry.st_size != size:
            return "mismatch"
        with path.open("rb") as handle:
            actual = hashlib.sha256(handle.read(size + 1)).hexdigest()
        return "matched" if actual == expected else "mismatch"
    except FileNotFoundError:
        return "missing"
    except (OSError, ValueError):
        return "unreadable"


def probe(broker: str, terminal: Path, sdk: Path) -> dict:
    if broker not in BROKERS:
        raise ValueError("unsupported broker")
    mini = terminal if terminal.name.lower() == "userdata_mini" else terminal / "userdata_mini"
    mini_status = _inspect(mini, directory=True)
    queue = _inspect(mini / "up_queue_xtquant") if mini_status == "present" else "not_checked"

    major, minor = sys.version_info[:2]
    abi = f"{major}{minor}"
    runtime = {
        "windows_x64": sysconfig.get_platform() == "win-amd64",
        "supported_cpython": sys.implementation.name == "cpython" and abi in CLIENT,
    }
    files = COMMON.copy()
    if abi in CLIENT:
        files[f"xtpythonclient.cp{abi}-win_amd64.pyd"] = CLIENT[abi]
    checks = {name: _inspect(sdk / name, fingerprint=pin) for name, pin in files.items()}
    return {
        "broker": broker,
        "python": f"{major}.{minor}",
        **runtime,
        "xtquant_250807": checks,
        "userdata_mini": mini_status,
        "up_queue_xtquant": queue,
        "local_checks_ok": (
            all(runtime.values()) and queue == "present"
            and all(value == "matched" for value in checks.values())
        ),
        "account_checked": False,
        "simulation_verified": False,
        "execution_enabled": False,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] not in BROKERS:
        print("Usage: qmt_probe.py {huatai|boci} QMT_ROOT XTQUANT_DIR", file=sys.stderr)
        return 2
    result = probe(argv[0], Path(argv[1]), Path(argv[2]))
    print(json.dumps(result, indent=2))
    return 0 if result["local_checks_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
