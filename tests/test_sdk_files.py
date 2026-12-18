import hashlib
from pathlib import Path
from unittest.mock import patch

from broker_gateway.adapters._sdk_files import file_status


def test_replaced_package(tmp_path):
    chosen, replacement = tmp_path / "chosen", tmp_path / "replacement"
    chosen.write_bytes(b"pinned")
    replacement.write_bytes(b"unsafe")
    with patch.object(Path, "lstat", side_effect=[chosen.stat(), replacement.stat()]):
        assert file_status(chosen, 6, hashlib.sha256(b"pinned").hexdigest()) == "mismatch"
