# test_auto_renew.test_opt_in_during_authorize

## Inputs
Temporary selection, fake HTTP and a future or invalid end date.

## Outputs
Check atomic approval plus opt-in. An invalid option leaves settings unchanged. Standard simulation write denial persists even when reads recover.

## SQL schema
Temporary Store created by test_auto_renew.gateway. Account sync reads commands(account_ref, state, command_json, result_json, created_at), writes events(seq, event_type, payload_json, acknowledged), meta(key, value). Source src/broker_gateway/store.py Store.__init__. No external IO.
