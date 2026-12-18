# cli.login_tiger

## Inputs / Outputs — 2026-12-18
Settings for Tiger. Prompt locally for 17 ASCII digits on first login, preserve signature and selected account. Delegate to PKCE and confirm PAPER via list_accounts. No account output or automatic synchronization.

## SQL schema
No SQL.

On failed PAPER verification discard only the newly written account selection; retain an existing selection.
