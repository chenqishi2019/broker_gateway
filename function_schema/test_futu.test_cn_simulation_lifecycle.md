# test_cn_simulation_lifecycle
若 403 期间授权延长，拒绝交易后仍须保留新到期日，停止新委托。只操作原临时配置和测试库。

## Inputs
Temporary local Futu settings with quote:read and optional quote:write, a selected CN simulation account, CLI approval and an isolated HTTPX mock.

## Outputs
Exercise the execution engine. Require a ready snapshot with private grant details omitted, exact order and cancel routes on the same OAuth session, cancellation while paused, and fail-closed handling of denied writes until renewed local approval.

## SQL schema
Test-only schema from src/broker_gateway/store.py Store.__init__ and function_schema/store.Store.__init__.md. Store reads and writes commands(command_id, payload_hash, command_json, state, result_json, account_ref, run_id, created_at, notional, reserved, trade_day) and events(seq, event_type, payload_json, acknowledged) via ExecutionEngine. No direct SQL.
