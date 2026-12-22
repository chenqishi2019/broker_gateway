# test_renewal.test_fixed_term_without_enrollment

## Inputs
Synthetic grant, no active auto-renew, frozen confirmation time.

## Outputs
Shared local fixed-term function returns the exact approved UTC deadline and updates only that field.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
