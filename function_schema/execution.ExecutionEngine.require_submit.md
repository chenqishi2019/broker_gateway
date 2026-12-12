# execution.ExecutionEngine.require_submit

## Inputs
command: original validated command; policy: exact local permission snapshot before asynchronous preflight.

## Outputs
None, or GatewayError when the platform lease or command TTL is invalid or account/run identity changed. place_order additionally requires fresh synchronization, unchanged policy, and unexpired local new-order authorization. cancel_order may proceed while locally paused, unsynchronized, or new-order authorization expired; before actual HTTP it rechecks broker/account/environment/market/run/epoch identity. Invoked synchronously after OAuth refresh and immediately before brokerage HTTP mutation.

## SQL schema
No SQL. Reads private local config; connection lease uses local monotonic time.

## Signature
`ExecutionEngine.require_submit(self, command: dict, policy: dict)`
