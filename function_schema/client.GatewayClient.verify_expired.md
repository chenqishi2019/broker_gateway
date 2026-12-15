# client.GatewayClient.verify_expired

## 委托预留与对账

Input is an expired command reference, operation, current account/run/epoch and the sequence plus SHA-256 of a pre-dispatch event. Require current binding, matching durable event, connected synchronized account and expiry. Re-emit the known result or report expired if no local command exists. On uncertainty emit no release. No broker IO or order mutation.

## SQL

SQLite schema in src/broker_gateway/store.py::Store.__init__. Read events.seq/event_type/payload_json, commands.command_id/command_json/result_json in the existing ledger. Only append command_result using Store.emit to events(event_type,payload_json). Tests use isolated temporary files.
