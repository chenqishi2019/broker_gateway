# emt.emquant_preflight

## Signature
`emquant_preflight(installer: str | Path | None = None) -> dict`

## Inputs
Explicit local installer path or EMQUANT_INSTALLER. Never access the installed terminal, user profile or trading directory.

## Outputs
Local diagnostics with broker, terminal_version, installer_status, blockers and ready/test_identity_verified always false. No loading, installation or credential IO.

## SQL schema
No SQL.
