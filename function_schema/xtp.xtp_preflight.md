# xtp.xtp_preflight

## Signature
`xtp_preflight(sdk_dir: str | Path | None = None) -> dict`

## Inputs
Local SDK checkout root or its Linux binaries directory. If omitted, consult XTP_SDK_DIR only. Read platform and interpreter metadata. Do not read any account, endpoint, device configuration or credential.

## Outputs
Local JSON report with broker, SDK version, library verification results, sdk_ok, platform_ok, python_ok, reasons in blockers, and test_identity_verified and ready always false. sdk_ok only checks both pinned files. Library checks do not establish account identity or dynamic loading. No broker calls or WSS events.

## SQL schema
No SQL.

## File inspection
Use the shared _sdk_files.file_status to verify official trading binaries.
