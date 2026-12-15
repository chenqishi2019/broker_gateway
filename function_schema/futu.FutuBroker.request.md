# futu.FutuBroker.request

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Only local simulation API routes. After token refresh validate _allows_write, exact account-specific POST route and market before before_submit and HTTP. HTTP 401/403 on a marked write pauses new orders for that same local grant until reauthorized. Never retry the mutation.
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`FutuBroker.request(self, method: str, path: str, *, params=None, body=None, before_submit=None, policy=None)`
