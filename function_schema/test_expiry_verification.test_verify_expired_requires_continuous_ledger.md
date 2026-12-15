# test_expiry_verification.test_verify_expired_requires_continuous_ledger

## 委托预留与对账

Temporary journal. Prove matching pre-dispatch evidence and binding, verify missing versus existing submissions, never call the broker or discard unknown outcomes.

## SQL

SQLite schema in src/broker_gateway/store.py::Store.__init__. Read events.seq/event_type/payload_json, commands.command_id/command_json/result_json in the existing ledger. Only append command_result using Store.emit to events(event_type,payload_json). Tests use isolated temporary files.
