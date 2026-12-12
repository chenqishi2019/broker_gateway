# test_execution.test_cancel_rechecks_binding_and_connection

## Inputs
Temporary local engine/store and a fake cancellable broker. Explicit known local order ID with matching account and run.

## Outputs
Expired local new-order authorization, pause, UNKNOWN or unsynchronized account still permit cancellation; new orders remain blocked. Wrong run/epoch/account, changed binding and lost connection lease reject cancellation before broker mutation.

## SQL schema
Temporary commands/events ledger follows Store.__init__. Seed a known accepted/unknown place command and persist independent cancel results; no external broker requests.

## Signature
`test_cancel_rechecks_binding_and_connection(local_engine)`
