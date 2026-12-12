# test_execution.test_terminal_event_follows_updated_snapshot

## Inputs
Isolated mock broker and SQLite ledger.

## Outputs
Assert post-trade account snapshot precedes terminal events; query aliases preserve per-run scope and terminal ledger state.

## SQL schema
Temporary commands/events only.

## Signature
`test_terminal_event_follows_updated_snapshot(local_engine)`
