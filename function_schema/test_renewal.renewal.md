# test_renewal.renewal
The mock token includes a refresh deadline earlier than the requested extension.

## Inputs
Temporary directory, patched terminal, fake credentials and an HTTPX MockTransport for Futu.

## Outputs
A previously confirmed CN simulation grant for test-run, obtained by select-account and authorize, with an expired deadline. No sockets or broker writes are permitted.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
