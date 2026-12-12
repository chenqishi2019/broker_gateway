# execution.ExecutionEngine.pause_locally

## Inputs
Validated protocol data; pause requires matching local account/run/binding.

## Outputs
Connection redirect denied, serialized command results, or locally persisted pause. No credential output.

## SQL schema
Use Store command ledger/outbox per store.Store.begin_command.md; pause updates private local configuration only.

## Signature
`ExecutionEngine.pause_locally(self, command: dict)`
