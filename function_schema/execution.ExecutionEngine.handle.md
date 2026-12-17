# execution.ExecutionEngine.handle

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Under the execution lock, refresh and reconcile before validating a new placement. Keep confirmed open orders on CN simulation, preserving lease, limits, idempotency and independent cancellation. Prefer a post-submit reconciled terminal result when available.
Durable command_result or explicit safe exception. place_order requires synchronized account and effective new-order authority. cancel_order requires a current platform lease, matching local account/run/epoch, and an existing local place command with confirmed broker order ID; local pause, account sync failure/UNKNOWN, and expired new-order authorization must not prevent cancellation. No credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
SQLite schema defined by Store.__init__: commands(command_id PK,payload_hash,command_json,state,result_json,account_ref,run_id,created_at,notional,reserved,trade_day), events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_type,payload_json,acknowledged), meta(key PK,value). Commands and result/outbox writes use BEGIN IMMEDIATE transactions. No credentials stored in SQLite.

## Signature
`ExecutionEngine.handle(self, command: dict)`

## 2026-12-17

渠道不允许交易时，拒绝包括撤单在内的运行命令。重复命令仍先返回已有结果，不进入适配器。

沿用 Store.begin_command、finish_command 和 emit 记录 commands(command_id,account_ref,run_id,payload_hash,command_json,state,result_json,created_at) 和 events(seq,event_type,payload_json,acknowledged)。来源 Store.__init__。
