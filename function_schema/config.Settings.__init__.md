# config.Settings.__init__

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Reject unsupported OS before any filesystem or secret IO. Supported runtime is POSIX Linux/macOS only. Otherwise return the documented value or safe exception; private files enforce POSIX 0600, directories 0700. No credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`Settings.__init__(self, directory: Path)`
