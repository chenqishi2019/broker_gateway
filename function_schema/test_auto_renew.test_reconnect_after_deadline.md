# test_auto_renew.test_reconnect_after_deadline

## Inputs
Temporarily advance the local clock after enrollment while the fake login and original device credentials are retained.

## Outputs
A valid, newly connected sync can extend an already elapsed rolling deadline from the current time after the broker account checks pass.

## SQL schema
Test-only SQLite via Store, defined in src/broker_gateway/store.py Store.__init__ and function_schema/store.Store.__init__.md. Creates or reads commands(command_id, payload_hash, command_json, state, result_json, account_ref, run_id, created_at, notional, reserved, trade_day). Tests can seed mock placements and set their state with Store.begin_command/finish_command. Sync reads or writes events(seq, event_type, payload_json, acknowledged) and meta(key, value). No production database or direct SQL.
