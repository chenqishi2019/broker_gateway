# cli.approve_account

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
For Futu authorize, require both confirmed trade:read and trade:write after listing simulation accounts, before modifying policy. Missing grants require local review. This does not restrict read-only selection or prove simulation-only account coverage.
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`approve_account(settings: Settings, args, broker)`
