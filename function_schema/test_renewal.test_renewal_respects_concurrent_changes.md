# test_renewal.test_renewal_respects_concurrent_changes

## Inputs
Expired synthetic grant and an independent pause, limit change or device re-pairing during the Futu account request.

## Outputs
Fail closed when the approved settings or pairing change, preserving the other writer's state.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
