# emt.emt_preflight

## Signature
`emt_preflight(sdk_dir: str | Path | None = None) -> dict`

## Inputs
Explicit local download directory or EMT_SDK_DIR. Use only the two official v2.27.0 SDK ZIP filenames and local platform metadata.

## Outputs
A local diagnostics report with broker, sdk_version, packages, sdk_ok for at least one verified archive, platform_ok, blockers and ready/test_identity_verified always false. No extraction, loading, login, submission or credential IO.

## SQL schema
No SQL.
