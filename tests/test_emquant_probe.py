"""Run the same offline tool delivered to owners, without a terminal or account."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest

from broker_gateway.adapters import emquant_files, emt
from broker_gateway.errors import GatewayError
from test_emquant_csv import ACCOUNT, files


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "emquant_probe.py"
SPEC = importlib.util.spec_from_file_location("emquant_probe", SCRIPT)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


@pytest.fixture
def export_dir(tmp_path):
    folder = tmp_path.resolve() / ACCOUNT
    folder.mkdir()
    for name, data in files().items():
        (folder / name).write_bytes(data)
    return folder


def test_isolated_demo(tmp_path):
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(SCRIPT), "--demo"],
        cwd=tmp_path, capture_output=True, check=True, timeout=10,
    )
    assert not result.stderr and not list(tmp_path.iterdir())
    report = json.loads(result.stdout)
    assert report["source"] == "synthetic" and report["local_checks_ok"]
    assert not any(report[key] for key in ("account_checked", "connected", "execution_enabled", "simulation_verified"))
    before, after = report["before_cancel"], report["after_cancel"]
    assert before["order_states"] == {"部分成交": 1} and before["cash"]["order_frozen"] == "1000"
    assert after["order_states"] == {"已撤": 1} and after["cash"]["order_frozen"] == "0"
    assert after["cash"]["available"] == "9010" and after["fills"] == 1
    assert after["positions_detail"][0]["available_now"] == "0"
    assert before["executions_detail"] == after["executions_detail"]


@pytest.mark.parametrize("encoding", ["cp1252", "gbk"])
def test_redirected_report(encoding, monkeypatch):
    out = io.BytesIO()
    stream = io.TextIOWrapper(out, encoding=encoding)
    monkeypatch.setattr(sys, "stdout", stream)
    assert probe.main(["--demo"]) == 0
    stream.flush()
    assert json.loads(out.getvalue())["before_cancel"]["order_states"] == {"部分成交": 1}


def test_export_check(export_dir, capsys, monkeypatch):
    monkeypatch.setattr(probe, "_select", lambda installer: export_dir)
    unrelated = export_dir / "unrelated.txt"
    unrelated.write_bytes(b"unrelated")
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in export_dir.iterdir()}
    assert probe.main([]) == 0
    output = capsys.readouterr().out
    info = json.loads(output)
    assert info["source"] == "local_exports" and info["local_checks_ok"]
    assert not info["simulation_verified"] and not info["connected"] and not info["execution_enabled"]
    assert info["fills"] == info["positions"] == info["orders"] == 1
    assert len(info["file_modified_range"]) == 2
    assert "cash" not in info and "600000" not in output
    with patch.object(sys.stdin, "isatty", return_value=True), patch.object(sys.stdout, "isatty", return_value=True):
        assert probe.main(["--details"]) == 0
    details = capsys.readouterr().out
    assert json.loads(details)["cash"]["order_frozen"] == "1000"
    assert json.loads(details)["orders_detail"][0]["filled_volume"] == "100"
    for marker in (ACCOUNT, str(export_dir.parent), "fixture-1", "offline-scan", "counter-1", "client-1", "exec-1"):
        assert marker not in output + details
    assert {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in export_dir.iterdir()} == before


@pytest.mark.parametrize("problem", ["missing", "account", "link", "large", "parent", "folder_link", "hardlink"])
def test_incomplete_or_wrong_folder(export_dir, capsys, monkeypatch, problem):
    path = export_dir / "cash.csv"
    if problem == "missing":
        path.unlink()
    elif problem == "account":
        path.write_bytes(path.read_bytes().replace(ACCOUNT.encode(), b"another-account"))
    elif problem == "link":
        destination = path.rename(export_dir / "data")
        path.symlink_to(destination)
    elif problem == "hardlink":
        (export_dir / "duplicate").hardlink_to(path)
    elif problem == "large":
        with path.open("wb") as handle:
            handle.truncate(emquant_files._MAX_BYTES + 1)
    elif problem == "parent":
        export_dir = export_dir / ".." / ACCOUNT
    elif problem == "folder_link":
        alias = export_dir.parent / "alias"
        alias.symlink_to(export_dir.parent, target_is_directory=True)
        export_dir = alias / ACCOUNT
    monkeypatch.setattr(probe, "_select", lambda installer: export_dir)
    monkeypatch.setattr(emquant_files.time, "sleep", lambda seconds: None)
    assert probe.main([]) == 1
    output = capsys.readouterr().out
    info = json.loads(output)
    assert not info["local_checks_ok"] and "positions" not in info and info["error"]
    assert ACCOUNT not in output and "another-account" not in output and str(export_dir.parent) not in output


def test_unstable_refresh(export_dir):
    # Same length replacements must still be noticed, even with a coarse filesystem clock.
    original = files()["cash.csv"]
    changed = original.replace(b"8000", b"7000")
    contents = [(raw, 123) for raw in files().values()]
    first, second = contents, [(changed, 123), *contents[1:]]
    with patch.object(emquant_files.time, "sleep"), \
            patch.object(emquant_files, "_read_table", side_effect=first + second[:1] + second * 2):
        assert emquant_files.inspect_exports(export_dir)[0]["cash"]["available"] == "7000"
    with patch.object(emquant_files.time, "sleep"), \
            patch.object(emquant_files, "_read_table", side_effect=(first + second[:1]) * 3):
        with pytest.raises(GatewayError):
            emquant_files.inspect_exports(export_dir)


def test_installer_only(tmp_path, monkeypatch, capsys):
    installer = tmp_path.resolve() / "private-installer.exe"
    data = b"test-only\r\n\x1a"
    installer.write_bytes(data)
    monkeypatch.setattr(emt, "_INSTALLER", (len(data), hashlib.sha256(data).hexdigest()))
    monkeypatch.setattr(probe, "_select", lambda check: installer)
    assert probe.main(["--installer"]) == 0
    output = capsys.readouterr().out
    assert "private-installer" not in output and json.loads(output)["installer_status"] == "verified"
    installer.write_bytes(data[::-1])
    assert probe.main(["--installer"]) == 1
    assert json.loads(capsys.readouterr().out)["installer_status"] == "mismatch"


def test_invalid_cli(capsys):
    with patch.object(probe, "_select", side_effect=AssertionError), patch.object(sys.stdout, "isatty", return_value=False):
        assert probe.main(["--details"]) == 2
        assert probe.main(["--demo", "private-path"]) == 2
        assert probe.main(["private-path"]) == 2
    output = capsys.readouterr()
    assert not output.out and "private-path" not in output.err
