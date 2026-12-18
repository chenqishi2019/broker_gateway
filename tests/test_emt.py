import hashlib
import json

from broker_gateway.adapters import emt
from broker_gateway.channels import channel_report


def test_package_checks_never_authorize_login(monkeypatch, tmp_path):
    monkeypatch.setenv("EMT_SDK_DIR", str(tmp_path))
    assert not emt.emt_preflight()["sdk_ok"]
    archive = tmp_path / "EMT_API_Python_V2.27.0.zip"
    content = b"isolated archive"
    archive.write_bytes(content)
    monkeypatch.setitem(emt._SDK_PACKAGES, archive.name, (len(content), hashlib.sha256(content).hexdigest()))
    (tmp_path / "EMT_API_CPP_V2.27.0.zip").write_bytes(b"other version")
    report = emt.emt_preflight()
    assert report["sdk_ok"] and report["packages"][archive.name] == "verified"
    assert report["packages"]["EMT_API_CPP_V2.27.0.zip"] == "mismatch"
    assert not report["ready"] and not report["test_identity_verified"]
    assert str(tmp_path) not in json.dumps(report)
    archive.write_bytes(content[::-1])
    assert not emt.emt_preflight(tmp_path)["sdk_ok"]


def test_windows_installer_is_never_executed(monkeypatch, tmp_path):
    monkeypatch.delenv("EMQUANT_INSTALLER", raising=False)
    assert emt.emquant_preflight()["installer_status"] == "not_configured"
    path = tmp_path / "installer.exe"
    monkeypatch.setenv("EMQUANT_INSTALLER", str(path))
    assert emt.emquant_preflight()["installer_status"] == "missing"
    content = b"x" * (1024 * 1024 + 1)
    path.write_bytes(content)
    monkeypatch.setattr(emt, "_INSTALLER", (len(content), hashlib.sha256(content).hexdigest()))
    report, = channel_report("emquant")
    assert report["mode"] == "diagnostics" and report["guide"] == "docs/Emquant.md"
    assert report["windows_probe"].endswith("emquant_probe.py")
    assert report["offline_demo"].endswith("emquant_probe.py --demo")
    assert report["installer_status"] == "verified"
    assert not report["ready"] and not report["test_identity_verified"]
