# test_renewal.test_expired_grant_renews_only_deadline

## Inputs
Isolated expired simulation authorization and confirmed terminal input.

## Outputs
The broker account is checked. The deadline is seven days from confirmation and all other account and binding fields are identical.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
