# test_auto_renew.test_periodic_renewal_survives_restart

## Inputs
Temporary gateway, valid fake session, two simulated windows, new Settings object and engine on the same temporary directory. No terminal or network.

## Outputs
The periodic worker rolls the deadline twice across a restart. An intermediate normal sync leaves the second period intact. Status shows the local setting, disabling it preserves the current deadline.

## SQL schema
Same test-only SQLite as test_auto_renew.gateway.md. Engine startup and snapshots use Store commands(command_id, account_ref, state, result_json, command_json, created_at), events(seq,event_type,payload_json,acknowledged) and meta(key,value). Source src/broker_gateway/store.py Store.__init__. No direct SQL.
