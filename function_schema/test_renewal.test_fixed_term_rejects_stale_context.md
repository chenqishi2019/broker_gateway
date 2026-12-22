# test_renewal.test_fixed_term_rejects_stale_context

## Inputs
Isolated enabled grant with a stale binding epoch, enrollment or pairing from a local confirmation preview, invalid day type, or broker permission mismatch.

## Outputs
Raise GatewayError and preserve authorization and enrollment. Stale local input never reaches the adapter.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
