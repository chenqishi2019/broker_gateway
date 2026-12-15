# futu.FutuBroker.request

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Immediately after obtaining the token, refuse a non-GET operation without its explicit trade:write scope. New orders also require trade:read, while cancellation of a known local order needs write scope. This local preflight is before before_submit and broker HTTP. No order was submitted if this check fails.
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`FutuBroker.request(self, method: str, path: str, *, params=None, body=None, before_submit=None)`
