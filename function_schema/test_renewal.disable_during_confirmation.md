# test_renewal.disable_during_confirmation

## Inputs
Local renewal confirmation prompt or read-only simulation request in a test.

## Outputs
Disable auto-renew from another Settings instance and return the usual confirmation phrase or synthetic response.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
