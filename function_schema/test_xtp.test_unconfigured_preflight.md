# test_xtp.test_unconfigured_preflight

## Inputs
pytest monkeypatch and a temporary working directory without a configured SDK.

## Outputs
Assert no implicit current-directory discovery. Only an explicit local path is eligible. No account or configuration IO.

## SQL schema
No SQL.
