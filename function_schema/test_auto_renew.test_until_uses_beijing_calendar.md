# test_auto_renew.test_until_uses_beijing_calendar

## Inputs
Temporary enabled gateway, original session credentials and a near-future Shanghai calendar date.

## Outputs
The snapshot reports an active extension ending at the end of the specified date in Beijing. Once the final period is granted, report false and null. A second sync cannot extend the grant beyond that limit.

## SQL schema
Test-only SQLite via Store, defined in src/broker_gateway/store.py Store.__init__ and function_schema/store.Store.__init__.md. Creates or reads commands(command_id, payload_hash, command_json, state, result_json, account_ref, run_id, created_at, notional, reserved, trade_day). Tests can seed mock placements and set their state with Store.begin_command/finish_command. Sync reads or writes events(seq, event_type, payload_json, acknowledged) and meta(key, value). No production database or direct SQL.
