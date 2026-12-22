# test_renewal.test_explicit_fixed_term

## Inputs
Isolated active renewal fixture with automatic renewal and 1 or 30 days requested.

## Outputs
Preview is offline, shows the term change and enrollment warning, and leaves settings unchanged. Confirmation checks the account and applies the fixed date with enrollment off. All other fields persist.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
