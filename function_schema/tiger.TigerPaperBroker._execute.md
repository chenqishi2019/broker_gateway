# tiger.TigerPaperBroker._execute

## Inputs
Local policy, one-shot gate with operation, broker order ID or command ID, optional order payload.

## Outputs
Verify broker PAPER grant and account again before submission. Redact SDK errors and preserve ambiguity after transport starts.

## SQL schema
No direct SQL.

For cancels accept the original local command and its verified receipt. Never allow a missing original or mismatched binding. Only explicit parameter/permission rejections are unambiguous after transport starts.
