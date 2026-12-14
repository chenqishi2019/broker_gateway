# client.GatewayClient.run

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
SQLite schema defined by Store.__init__: commands(command_id PK,payload_hash,command_json,state,result_json,account_ref,run_id,created_at,notional,reserved,trade_day), events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_type,payload_json,acknowledged), meta(key PK,value). Commands and result/outbox writes use BEGIN IMMEDIATE transactions. No credentials stored in SQLite.

## Signature
`GatewayClient.run(self)`

## Upgrade failures
Disable execution when an HTTP handshake fails. Only HTTP 500, 502, 503 and 504 join the existing bounded reconnect backoff on the original address. Other status codes, including redirects, stop the loop with a sanitized GatewayError. No pairing or brokerage submission is retried.
