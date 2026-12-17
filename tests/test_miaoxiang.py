"""The Miaoxiang checker never opens a session, even for matching bytes."""
import hashlib

from broker_gateway.adapters import miaoxiang


def test_no_credentials_or_package(monkeypatch):
    monkeypatch.delenv("MIAOXIANG_SKILL_ZIP", raising=False)
    monkeypatch.delenv("MX_APIKEY", raising=False)
    result = miaoxiang.miaoxiang_preflight()
    assert result["broker"] == "miaoxiang"
    assert result["package_status"] == "not_provided"
    assert result["blockers"] and not result["ready"] and not result["sdk_ok"]


def test_rejects_untrusted_files(tmp_path, monkeypatch):
    file = tmp_path / "local-bundle.zip"
    file.write_bytes(b"x" * miaoxiang._SIZE)
    link = tmp_path / "link.zip"
    link.symlink_to(file)
    for path in (tmp_path / "missing.zip", tmp_path, file, link):
        monkeypatch.setenv("MIAOXIANG_SKILL_ZIP", str(path))
        result = miaoxiang.miaoxiang_preflight()
        assert not result["sdk_ok"] and result["package_status"] == "mismatch"
        assert str(tmp_path) not in str(result)


def test_match_never_enables_sync(tmp_path, monkeypatch):
    path = tmp_path / "bundle.zip"
    contents = b"offline sample"
    path.write_bytes(contents)
    monkeypatch.setattr(miaoxiang, "_SIZE", len(contents))
    monkeypatch.setattr(miaoxiang, "_SHA256", hashlib.sha256(contents).hexdigest())
    monkeypatch.setenv("MIAOXIANG_SKILL_ZIP", str(path))
    result = miaoxiang.miaoxiang_preflight()
    assert result["sdk_ok"] and result["package_status"] == "matched"
    assert not result["security_ok"] and not result["test_identity_verified"] and not result["ready"]
    link = tmp_path / "link.zip"
    link.symlink_to(path)
    monkeypatch.setenv("MIAOXIANG_SKILL_ZIP", str(link))
    assert not miaoxiang.miaoxiang_preflight()["sdk_ok"]
