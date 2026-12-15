# execution.ExecutionEngine.reconcile

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Invalid CN fill quantities or average prices leave both placement and cancellation unresolved until a valid report arrives.
An interrupted cancellation needs a terminal target report before automatic recovery. Reject conflicts between broker IDs and gateway remarks.
Persist UNKNOWN for ambiguous or contradictory order reports until a unique consistent report arrives. Preserve confirmed order ID and cumulative fill for recovery. Missing accepted orders stay reserved.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
SQLite schema defined by Store.__init__: commands(command_id PK,payload_hash,command_json,state,result_json,account_ref,run_id,created_at,notional,reserved,trade_day), events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_type,payload_json,acknowledged), meta(key PK,value). Commands and result/outbox writes use BEGIN IMMEDIATE transactions. No credentials stored in SQLite.

For interrupted cancel commands, resolve the target broker order ID through the referenced local place_order command. Preserve partial cumulative fills; no blind cancellation retry.

## Signature
`ExecutionEngine.reconcile(self, account_ref: str, orders: list[dict])`
