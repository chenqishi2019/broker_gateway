# futu.FutuBroker.snapshot

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Require one matching simulation account. Preserve fresh readings with status auth_required after a stored write denial or an enabled policy failing _allows_write. Do not expose OAuth or local grant metadata. Read-only selections are unaffected.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

Before publishing, repeat cash and position reads and compare quantity/available quantity/cost plus cash/frozen balances. A change fails the snapshot closed; moving valuation-only fields do not block publication.

## Signature
`FutuBroker.snapshot(self, policy: dict, history_since: str | None=None)`
