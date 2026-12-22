# test_renewal.test_invalid_fixed_term

## Inputs
Isolated active renewal with missing run, expired grant, out-of-range term or cancellation.

## Outputs
Reject without changing the original policy or automatic enrollment, no broker call.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
