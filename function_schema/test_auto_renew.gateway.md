# test_auto_renew.gateway

## Inputs
Synthetic renewal fixture, temporary state directory, simulated Futu transport and monkeypatch.

## Outputs
GatewayClient with a live local lease, the original session's fake credentials from fixture setup, and a one-hour test grant. Terminal prompts and sockets are forbidden. No real account or device is used.

## SQL schema
Test-only SQLite via Store, defined in src/broker_gateway/store.py Store.__init__ and function_schema/store.Store.__init__.md. Creates or reads commands(command_id, payload_hash, command_json, state, result_json, account_ref, run_id, created_at, notional, reserved, trade_day). Tests can seed mock placements and set their state with Store.begin_command/finish_command. Sync reads or writes events(seq, event_type, payload_json, acknowledged) and meta(key, value). No production database or direct SQL.
