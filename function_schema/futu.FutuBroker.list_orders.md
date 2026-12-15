# futu.FutuBroker.list_orders

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
For filled quantities, compare reported average fill prices numerically across current and historical rows. Conflicts invalidate synchronization.
Merge matching IDs across current and history endpoints. Fail closed for invalid IDs, conflicting order data or unsupported statuses.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`FutuBroker.list_orders(self, policy: dict, history_since: str | None=None)`
