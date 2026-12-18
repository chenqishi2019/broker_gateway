"""Explicit, credential-free native import check for the Linux MyQuant wheel."""
from __future__ import annotations

import platform
import subprocess
import sys
import tempfile
from importlib.machinery import ExtensionFileLoader
from importlib.metadata import PackageNotFoundError, version


# Never interpret an early exit(0) inside a vendor library as a successful probe.
_OK, _NO_FILTER, _INVALID = 41, 42, 43


def _deny_network() -> None:
    """Install a network filter in the disposable probe before SDK import."""
    import ctypes as ct
    import errno

    lib = ct.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ct.c_uint32]
    lib.seccomp_init.restype = ct.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ct.c_char_p]
    lib.seccomp_rule_add.argtypes = [ct.c_void_p, ct.c_uint32, ct.c_int, ct.c_uint]
    lib.seccomp_load.argtypes = lib.seccomp_release.argtypes = [ct.c_void_p]
    lib.seccomp_release.restype = None
    # libseccomp seccomp.h: SCMP_ACT_ALLOW and SCMP_ACT_ERRNO(EPERM).
    ctx = lib.seccomp_init(0x7FFF0000)
    if not ctx:
        raise OSError("seccomp_init")
    try:
        for name in (b"socket", b"connect", b"io_uring_setup"):
            number = lib.seccomp_syscall_resolve_name(name)
            if number < 0 or lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, number, 0):
                raise OSError("seccomp_rule_add")
        if lib.seccomp_load(ctx):
            raise OSError("seccomp_load")
    finally:
        lib.seccomp_release(ctx)


def _probe() -> int:
    try:
        _deny_network()
    except (AttributeError, OSError):
        return _NO_FILTER
    try:
        if version("gmtrade") != "3.0.6" or version("protobuf") != "3.20.3":
            return _INVALID
        from gmtrade.csdk import c_sdk

        if not isinstance(c_sdk.__loader__, ExtensionFileLoader):
            return _INVALID
        from gmtrade.api import trade

        if trade.get_version() != "3.0.6" or not trade.gmi_get_c_version():
            return _INVALID
        # Exercise the same protobuf classes as the read worker. Never invoke
        # login, token/endpoint setup, start, queries or mutations.
        for request, response, query in (
            (trade.GetCashReq, trade.Cashes, trade.py_gmi_get_cash),
            (trade.GetPositionsReq, trade.Positions, trade.py_gmi_get_positions),
            (trade.GetOrdersReq, trade.Orders, trade.py_gmi_get_orders),
            (trade.GetExecrptsReq, trade.ExecRpts, trade.py_gmi_get_execution_reports),
        ):
            body = request(account_id="offline").SerializeToString()
            if (not callable(query) or request.FromString(body).account_id != "offline"
                    or response.FromString(b"").data):
                return _INVALID
    except (Exception, SystemExit):
        return _INVALID
    return _OK


def gmtrade_preflight() -> dict:
    """Run only for an explicitly selected gmtrade channel."""
    blockers = []
    platform_ok = (sys.platform == "linux" and platform.machine() == "x86_64"
                   and platform.libc_ver()[0] == "glibc")
    python_ok = sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 10)
    if not platform_ok:
        blockers.append("需要 Linux x86_64 和 glibc。")
    if not python_ok:
        blockers.append("需要 CPython 3.10。")
    versions = {}
    for package, required in (("gmtrade", "3.0.6"), ("protobuf", "3.20.3")):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = None
        if versions[package] != required:
            blockers.append(f"需在独立虚拟环境安装 {package}=={required}。")
    status = "skipped"
    if not blockers:
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = subprocess.run(
                    [sys.executable, "-I", "-m", __name__], cwd=directory, env={}, timeout=10,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            status = {_OK: "ok", _NO_FILTER: "isolation_error", _INVALID: "invalid_sdk"}.get(
                result.returncode, "load_failed")
        except subprocess.TimeoutExpired:
            status = "timeout"
        except OSError:
            status = "load_failed"
        if status == "isolation_error":
            blockers.append("无法启用离线网络隔离，请检查 libseccomp.so.2 及系统权限。未加载 SDK。")
        elif status != "ok":
            blockers.append("掘金原生库自检未通过，请检查网关安装、SDK 依赖及系统动态库。")
    return {"sdk_version": versions["gmtrade"], "platform_ok": platform_ok, "python_ok": python_ok,
            "protobuf_ok": versions["protobuf"] == "3.20.3", "native_status": status,
            "account_checked": False, "blockers": blockers}


if __name__ == "__main__":
    sys.exit(_probe())
