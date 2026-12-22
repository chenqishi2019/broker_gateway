# test_auto_renew.test_no_automatic_extension
Additional case covers a local cap edited outside set_policy while the enrollment marker is still present. No additional database access.

## Inputs
Synthetic account in each disabled, paused, denied, disconnected, changed-device, replaced session token or changed-login state. The test retains the initial fake credentials before any local replacement.

## Outputs
No deadline extension or restoration of permissions under an unsafe condition. A simulated authentication failure can abort the sync. Report false and null if enrollment is absent, disabled or does not match the device or grant.

## SQL schema
Test-only SQLite via Store, defined in src/broker_gateway/store.py Store.__init__ and function_schema/store.Store.__init__.md. Creates or reads commands(command_id, payload_hash, command_json, state, result_json, account_ref, run_id, created_at, notional, reserved, trade_day). Tests can seed mock placements and set their state with Store.begin_command/finish_command. Sync reads or writes events(seq, event_type, payload_json, acknowledged) and meta(key, value). No production database or direct SQL.
