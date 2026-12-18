# execution.ExecutionEngine._dispatch

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Require a nonempty, distinct placement identity or exact cancellation target ID. An invalid receipt is UNKNOWN and must never be retried as an explicit rejection.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
SQLite schema defined by Store.__init__: commands(command_id PK,payload_hash,command_json,state,result_json,account_ref,run_id,created_at,notional,reserved,trade_day), events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_type,payload_json,acknowledged), meta(key PK,value). Commands and result/outbox writes use BEGIN IMMEDIATE transactions. No credentials stored in SQLite.

## Signature
`ExecutionEngine._dispatch(self, command: dict, policy: dict)`

## Tiger PAPER cancel
For tiger_paper only, require an accepted original command from this binding. Forward original payload, command identity and previous verified receipt from Store.get_command to the adapter for live matching. No new database fields. Read commands(command_id,account_ref,run_id,command_json,state,result_json), source Store.__init__.
