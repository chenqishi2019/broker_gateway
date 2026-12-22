# test_auto_renew.test_public_renewal_ignores_unverified_fields

## Inputs
Isolated Futu fixture with a stale rule, invalid final date, wrong run, changed account, or injected per-account renewal keys.

## Outputs
Emit only false and null. Never disclose private values or change the grant.

## SQL schema
Temporary SQLite via Store, defined by src/broker_gateway/store.py Store.__init__. Read commands(account_ref,state,created_at) and write events(seq,event_type,payload_json,acknowledged) and meta(key,value) through snapshot. No direct SQL.
