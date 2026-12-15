# client.GatewayClient.receive

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
SQLite schema defined by Store.__init__: commands(command_id PK,payload_hash,command_json,state,result_json,account_ref,run_id,created_at,notional,reserved,trade_day), events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_type,payload_json,acknowledged), meta(key PK,value). Commands and result/outbox writes use BEGIN IMMEDIATE transactions. No credentials stored in SQLite.

## Signature
`GatewayClient.receive(self, websocket, queue)`

## 委托预留与对账

Accept verify_expired as a dedicated, non-trading control frame. Serialize it behind outstanding work in the same session.

## SQL

SQLite schema in src/broker_gateway/store.py::Store.__init__. Read events.seq/event_type/payload_json, commands.command_id/command_json/result_json in the existing ledger. Only append command_result using Store.emit to events(event_type,payload_json). Tests use isolated temporary files.
