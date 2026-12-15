# execution.ExecutionEngine._receipt

## Inputs
Adapter result following a local mutation, command, and optional expected cancellation target ID.

## Outputs
Return an order result envelope or raise UnknownOrder when identity is missing, invalid, reused or contradictory.

## SQL schema
Via Store only. commands(command_id, account_ref, state, command_json, result_json) defined by Store.__init__. Tests use temporary Store data only.

## Signature
`ExecutionEngine._receipt(self, answer: dict, command: dict, target: str | None = None)`
