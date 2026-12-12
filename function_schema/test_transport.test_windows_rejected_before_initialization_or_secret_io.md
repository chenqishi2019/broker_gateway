# test_transport.test_windows_rejected_before_initialization_or_secret_io

## Inputs
Isolated temporary path and a module-local platform fixture reporting win32; fake secret dict only.

## Outputs
CLI initialization and direct private read/write fail clearly before creating directories or storing secrets. Tests do not attempt Windows ACL emulation.

## SQL schema
None.

## Signature
`test_windows_rejected_before_initialization_or_secret_io(tmp_path, monkeypatch)`
