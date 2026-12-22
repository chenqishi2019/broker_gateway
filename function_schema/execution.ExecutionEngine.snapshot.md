# execution.ExecutionEngine.snapshot

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Only Futu CN simulation snapshots derive auto_renew (boolean) and auto_renew_until (UTC ISO or null) from the verified local rule. Ignore these keys from any account grant. Do not include the private rule, device, grant digest or credentials. The fields are informational only and leave execution checks unchanged.
Runtime-only CN SIMULATE policy flags order_reservations and expiry_verification cannot be supplied by private settings. Annotate CN positions with unsettled_qty before upload and refresh this after changed reconciliation results.
Only CN SIMULATE advertises policy.order_reservations=true, never persisted in private settings. Preserve broker net cash and sellable quantity. Publish a second consistent snapshot after changed reconciliation results.
Keep futu_cn_simulate and futu_write_denied local. Remove both before queuing any event or returning a snapshot.
Respect an adapter's auth_required status even when local authorization has not expired. Keep fresh balances and reconciliation, drop new-order readiness until both grants and synchronization are restored. UNKNOWN orders still take precedence.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
SQLite meta(key TEXT PRIMARY KEY, value TEXT) as defined by src/broker_gateway/store.py Store.__init__. Read and upsert the account-specific cn_unsettled key. Its JSON contains a Shanghai trade_day and quantities by stock_id. No schema migration. BEGIN IMMEDIATE via Store.connect.
SQLite schema defined by Store.__init__: commands(command_id PK,payload_hash,command_json,state,result_json,account_ref,run_id,created_at,notional,reserved,trade_day), events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_type,payload_json,acknowledged), meta(key PK,value). Commands and result/outbox writes use BEGIN IMMEDIATE transactions. No credentials stored in SQLite.

## Signature
`ExecutionEngine.snapshot(self, account_ref: str)`

## 2026-12-17

仅同步已核对渠道和账户的模拟快照。未开放交易的适配器只上传最小只读权限，不声明下单能力。

沿用 Store.commands 读取 commands(account_ref,state,created_at) 和 Store.emit 写 events(seq,event_type,payload_json,acknowledged)，来源 Store.__init__。无表结构调整。

## Tiger PAPER recovery
Include the creation time of each unresolved cancellation's original local placement when querying broker history. Read commands(command_id,created_at,command_json,account_ref,run_id) via Store.get_command. Source Store.__init__.
