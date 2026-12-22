# test_renewal.test_preview_or_no_consent_preserves_grant
Include redirected output, and verify that an earlier local broker login deadline is flagged during preview.

## Inputs
Synthetic grant, preview or missing confirmation and a mock terminal.

## Outputs
No authorization change or broker requests without consent. The preview is offline and shows the intended account suffix and run.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
