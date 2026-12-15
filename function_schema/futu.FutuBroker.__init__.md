# futu.FutuBroker.__init__

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Keep a Settings reference for checking the current private policy and persisting broker denials for explicit CN simulation grants.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`FutuBroker.__init__(self, settings, client: httpx.AsyncClient | None=None)`
