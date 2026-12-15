# test_scope_downgrade_keeps_sync_and_blocks_orders(tmp_path, scope)

## Inputs
Temporary gateway with a locally authorized fake simulation account. Replace the earlier read and write grant with read-only or missing scopes.

## Outputs
The engine continues publishing cash and holdings with auth_required, blocks new orders and includes no OAuth secrets or scope metadata in pending events.

## SQL schema
Test-only SQLite store created by `src/broker_gateway/store.py` Store.__init__, documented in `function_schema/store.Store.__init__.md`. ExecutionEngine and Store read/write commands (command_id, payload_hash, command_json, state, result_json, account_ref, run_id, created_at, notional, reserved, trade_day) and events (seq, event_type, payload_json, acknowledged). No direct SQL or live data.
