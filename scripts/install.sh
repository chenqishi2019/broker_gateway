#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python_bin="${GATEWAY_PYTHON:-python3}"
"$python_bin" -c 'import os, sys; assert os.name == "posix" and sys.platform in ("linux", "darwin"), "Linux/macOS only; Windows is not supported"; assert sys.version_info >= (3,10), "Python 3.10+ required"'
"$python_bin" -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/broker-gateway --help
