# test_tiger.test_sdk_offline

## Inputs
The isolated SDK fixture, synthetic OAuth or legacy authentication mode, monkeypatch and log capture.

## Outputs
Exercise real SDK client and object mapping locally with synthetic responses. Verify the serialized read methods, account ID and market filters. In OAuth mode assert use of the state directory and Bearer-only queries with no signatures or secret exposure. Never contact a broker or load an existing account.

## SQL schema
No SQL access.
