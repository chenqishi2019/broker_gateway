import hashlib
import json

import pytest

from broker_gateway.adapters import xtp


def test_unconfigured_preflight(monkeypatch, tmp_path):
    monkeypatch.delenv("XTP_SDK_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "vnxtptrader.so").write_bytes(b"ignored")
    report = xtp.xtp_preflight()
    assert report["broker"] == "xtp"
    assert report["libraries"] == {}
    assert not report["sdk_ok"] and not report["ready"]
    assert any("XTP_SDK_DIR" in reason for reason in report["blockers"])


@pytest.mark.parametrize("system,machine,version", [
    ("Linux", "x86_64", (3, 9)),
    ("Darwin", "arm64", (3, 12)),
])
def test_sdk_validation_keeps_trading_disabled(monkeypatch, tmp_path, system, machine, version):
    directory = tmp_path / "bin/Linux/centos7+python3.9"
    directory.mkdir(parents=True)
    for name in ("libxtptraderapi.so", "vnxtptrader.so"):
        content = name.encode()
        (directory / name).write_bytes(content)
        monkeypatch.setitem(xtp._LIBRARIES, name, (len(content), hashlib.sha256(content).hexdigest()))
    monkeypatch.setenv("XTP_SDK_DIR", str(tmp_path))
    monkeypatch.setattr(xtp.platform, "system", lambda: system)
    monkeypatch.setattr(xtp.platform, "machine", lambda: machine)
    monkeypatch.setattr(xtp.sys, "version_info", version)
    report = xtp.xtp_preflight()
    assert report == xtp.xtp_preflight(directory)
    assert report["sdk_ok"] is True
    assert report["platform_ok"] is (system == "Linux")
    assert report["python_ok"] is (version == (3, 9))
    assert report["test_identity_verified"] is False
    assert report["ready"] is False
    assert report["blockers"]


def test_invalid_sdk_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setenv("XTP_SDK_DIR", str(tmp_path / "ignored"))
    content = b"private"
    monkeypatch.setitem(xtp._LIBRARIES, "vnxtptrader.so", (len(content), "0" * 64))
    wrapper = tmp_path / "vnxtptrader.so"
    wrapper.write_bytes(content)
    report = xtp.xtp_preflight(tmp_path)
    assert report["libraries"] == {"vnxtptrader.so": "mismatch", "libxtptraderapi.so": "missing"}
    assert not report["sdk_ok"] and not report["ready"]
    assert "private" not in json.dumps(report) and str(tmp_path) not in json.dumps(report)
    (tmp_path / "libxtptraderapi.so").symlink_to(wrapper)
    assert xtp.xtp_preflight(tmp_path)["libraries"]["libxtptraderapi.so"] == "unreadable"
