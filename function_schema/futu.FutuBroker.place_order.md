# futu.FutuBroker.place_order

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Only accept a positive numeric order ID that can later be cancelled on this adapter. Missing or invalid receipts raise UnknownOrder.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Pass the exact policy to request for validation against the simulation order route after refresh.
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`FutuBroker.place_order(self, policy: dict, payload: dict, command_id: str, before_submit=None)`
