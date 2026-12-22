# client.pair

## 本机授权续期
写入未确认和已确认配对凭证时与本机续期共用短锁，网络等待期间释放。 无新增 SQL。

## Inputs
Settings and a one-time hidden pairing code. Existing credentials, if any, require the same stable integer owner.id and gateway_id; owner display metadata may change. The selected URL is validated and credentials remain local.

## Outputs
Sanitized gateway_id, owner, expires_at after credentials persist and pair_ack is accepted. Owner/device mismatch rejects before overwriting credentials. Renewal never clears SQLite events, command ledger or account policies; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
SQLite schema defined by Store.__init__: commands(command_id PK,payload_hash,command_json,state,result_json,account_ref,run_id,created_at,notional,reserved,trade_day), events(seq INTEGER PRIMARY KEY AUTOINCREMENT,event_type,payload_json,acknowledged), meta(key PK,value). Commands and result/outbox writes use BEGIN IMMEDIATE transactions. No credentials stored in SQLite.

## Signature
`pair(settings, code: str)`
