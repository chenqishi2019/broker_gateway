# test_auto_renew.test_other_channel_omits_renewal

## Inputs
Isolated local_engine fixture with a mock CN simulation account and injected renewal fields.

## Outputs
Omit both renewal fields from the account event. No real login or network.

## SQL schema
Temporary SQLite via Store, defined by src/broker_gateway/store.py Store.__init__. Read commands(account_ref,state,created_at) and write events(seq,event_type,payload_json,acknowledged) and meta(key,value) through snapshot. No direct SQL.
