# client.GatewayClient.execute

## Inputs
Validated protocol data; pause requires matching local account/run/binding.

## Outputs
Connection redirect denied, serialized command results, or locally persisted pause. No credential output.

## SQL schema
Use Store command ledger/outbox per store.Store.begin_command.md; pause updates private local configuration only.

## Signature
`GatewayClient.execute(self, queue)`

## 委托预留与对账

Route verify_expired to the read-only journal check under the engine lock. This frame must never enter engine.handle or a broker adapter.

## SQL

SQLite schema in src/broker_gateway/store.py::Store.__init__. Read events.seq/event_type/payload_json, commands.command_id/command_json/result_json in the existing ledger. Only append command_result using Store.emit to events(event_type,payload_json). Tests use isolated temporary files.
