# test_auto_renew.test_automatic_extension

## Inputs
Active synthetic device with its original session credentials and current simulation policy, no prior opt-in.

## Outputs
Enable once without a request. Sync returns a ready account with the original deadline plus seven days. Preserve all other policy fields and daily reservations, do not renew twice. Every queued account snapshot reports true and null for indefinite enrollment. Exclude all private rule fields, device information, grant digests and tokens.

## SQL schema
Test-only SQLite via Store, defined in src/broker_gateway/store.py Store.__init__ and function_schema/store.Store.__init__.md. Creates or reads commands(command_id, payload_hash, command_json, state, result_json, account_ref, run_id, created_at, notional, reserved, trade_day). Tests can seed mock placements and set their state with Store.begin_command/finish_command. Sync reads or writes events(seq, event_type, payload_json, acknowledged) and meta(key, value). No production database or direct SQL.
