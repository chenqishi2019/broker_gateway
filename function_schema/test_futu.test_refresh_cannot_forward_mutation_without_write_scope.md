# test_refresh_cannot_forward_mutation_without_write_scope(tmp_path, operation)

## Inputs
Expired synthetic full-scope OAuth token and a fake HTTP refresh that omits trade:write. Parameterized simulation placement and cancellation.

## Outputs
AuthenticationRequired after the refresh POST. Neither operation reaches the order endpoint.

## SQL schema
None.
