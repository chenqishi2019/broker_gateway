# test_auto_renew._configure

## Inputs
Temporary Settings and local auto-renew CLI switches.

## Outputs
Run the CLI for test-run only. No user interaction or network requests.

## SQL schema
No SQL. Temporary policy and pairing JSON only, per src/broker_gateway/config.py.
