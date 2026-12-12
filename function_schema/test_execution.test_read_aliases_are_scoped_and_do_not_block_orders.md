# test_execution.test_read_aliases_are_scoped_and_do_not_block_orders

## Inputs
Isolated mock broker and SQLite ledger.

## Outputs
Assert post-trade account snapshot precedes terminal events; query aliases preserve per-run scope and terminal ledger state.

## SQL schema
Temporary commands/events only.

## Signature
`test_read_aliases_are_scoped_and_do_not_block_orders(local_engine)`
