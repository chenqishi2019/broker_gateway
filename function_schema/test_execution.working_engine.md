# test_execution.working_engine

## Inputs
The local_engine fixture, backed by a temporary settings directory and test ledger.

## Outputs
Engine, account reference and mutable synthetic broker snapshot. The fixture grants two symbols and provides distinct accepted receipts without any order transport.

## SQL schema
Only temporary Store tables defined in Store.__init__, created by the local_engine fixture.

## Signature
`working_engine(local_engine)`
