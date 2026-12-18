# test_tiger.test_sdk_oauth_failure

## Inputs
Isolated SDK fixture, monkeypatch and log capture with a synthetic failed OAuth session.

## Outputs
Expired or unavailable authorization stops before any account request, never attempts signing and never leaks authentication errors.

## SQL schema
No SQL access.
