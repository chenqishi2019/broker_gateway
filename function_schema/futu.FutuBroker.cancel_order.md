# futu.FutuBroker.cancel_order

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Require the exact requested positive order ID on the cancellation receipt. Inconclusive acknowledgements raise UnknownOrder.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Pass the exact policy to request for account-specific simulation cancellation after refresh. No real endpoint is supported.
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`FutuBroker.cancel_order(self, policy: dict, order_id: str, before_submit=None)`
