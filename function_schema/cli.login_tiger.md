# cli.login_tiger

## Inputs
Initialized, locked tiger directory or separate tiger_paper directory and explicit --paper-trading flag. Prompt for a 17 digit account privately.

## Outputs
Keep OAuth profiles separate, reject mismatches and signature fallback, confirm one PAPER account before retaining new selection. No pairing or execution grant.

## SQL schema
No direct SQL.

For tiger_paper verify candidate credentials before replacing local state. Refuse other profiles. Previous read-only login flow unchanged.
