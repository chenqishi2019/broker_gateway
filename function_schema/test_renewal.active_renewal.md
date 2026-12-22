# test_renewal.active_renewal

## Inputs
Isolated renewal fixture with synthetic Futu CN account and HTTP transport.

## Outputs
Temporarily enable a ten-day grant with local auto-renew for test-run.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
