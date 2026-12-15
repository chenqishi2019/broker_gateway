# test_futu.test_futu_submission_uses_strings_and_never_real_path

## Inputs
Mock access token explicitly grants trade:read and trade:write for the simulated order request.
Isolated temporary local directories and explicitly fake broker/HTTP/WebSocket fixtures. No real tokens, accounts, SMTP or trades.

## Outputs
Behavior assertions for transport authentication, local permissions, durable order recovery or official HTTP mapping.

## SQL schema
Temporary Store ledger only, matching store.Store.__init__ contract; no production data.

## Signature
`test_futu_submission_uses_strings_and_never_real_path(tmp_path)`
