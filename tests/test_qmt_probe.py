import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "qmt_probe.py"
spec = importlib.util.spec_from_file_location("qmt_probe", SCRIPT)
qmt_probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qmt_probe)


@pytest.mark.parametrize("broker", ["huatai", "boci"])
def test_static_evidence_never_enables_trading(tmp_path, monkeypatch, capsys, broker):
    terminal = tmp_path.resolve() / "模拟终端"
    mini = terminal / "userdata_mini"
    mini.mkdir(parents=True)
    (mini / "up_queue_xtquant").write_bytes(b"private queue data")
    sdk = terminal.parent / "xtquant"
    sdk.mkdir()
    sample = b"raise RuntimeError('do not load')"
    pin = (len(sample), hashlib.sha256(sample).hexdigest())
    for name in ("__init__.py", "xtpythonclient.cp312-win_amd64.pyd"):
        (sdk / name).write_bytes(sample)
    monkeypatch.setattr(qmt_probe, "COMMON", {"__init__.py": pin})
    monkeypatch.setattr(qmt_probe, "CLIENT", {"312": pin})
    monkeypatch.setattr(qmt_probe, "sys", SimpleNamespace(version_info=(3, 12), implementation=sys.implementation))
    with patch.object(qmt_probe.sysconfig, "get_platform", return_value="win-amd64"), \
            patch.object(Path, "open", autospec=True, side_effect=Path.open) as opened:
        root = terminal if broker == "huatai" else mini
        assert qmt_probe.main([broker, str(root), str(sdk)]) == 0
    assert len(opened.call_args_list) == 2
    assert all(call.args[0].parent == sdk and call.args[1] == "rb" for call in opened.call_args_list)
    output = json.loads(capsys.readouterr().out)
    assert output["broker"] == broker
    assert output["local_checks_ok"]
    assert not output["account_checked"]
    assert not output["simulation_verified"]
    assert not output["execution_enabled"]


def test_missing_or_mismatched_files(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    (root / "userdata").mkdir()
    sdk = root / "xtquant"
    sdk.mkdir()
    (sdk / "__init__.py").write_bytes(b"x" * qmt_probe.COMMON["__init__.py"][0])
    result = qmt_probe.probe("huatai", root, sdk)
    assert result["userdata_mini"] == "missing"
    assert result["up_queue_xtquant"] == "not_checked"
    assert result["xtquant_250807"]["__init__.py"] == "mismatch"
    assert result["xtquant_250807"]["xttrader.py"] == "missing"
    (root / "userdata_mini").mkdir()
    monkeypatch.setattr(qmt_probe, "sys", SimpleNamespace(version_info=(3, 14), implementation=sys.implementation))
    result = qmt_probe.probe("boci", root, sdk)
    assert result["up_queue_xtquant"] == "missing"
    assert not result["supported_cpython"]
    assert not result["local_checks_ok"]


def test_path_restrictions(tmp_path):
    root = tmp_path.resolve()
    assert qmt_probe._inspect(Path("xtquant")) == "unsafe_path"
    assert qmt_probe._inspect(root / ".." / "xtquant") == "unsafe_path"
    target = root / "target"
    target.mkdir()
    (target / "up_queue_xtquant").touch()
    try:
        (root / "userdata_mini").symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("symbolic links unavailable")
    assert qmt_probe._inspect(root / "userdata_mini" / "up_queue_xtquant") == "unsafe_path"


def test_standalone_cli(tmp_path):
    cmd = [sys.executable, "-I", "-S", "-B", str(SCRIPT)]
    secret = "private-user-name"
    path = str(tmp_path.resolve() / secret)
    result = subprocess.run([*cmd, "boci", path, path], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 1
    assert not json.loads(result.stdout)["local_checks_ok"]
    assert secret not in result.stdout + result.stderr
    invalid = subprocess.run([*cmd, secret, path, path], capture_output=True, text=True, cwd=tmp_path)
    assert invalid.returncode == 2
    assert secret not in invalid.stdout + invalid.stderr
