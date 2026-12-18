# tiger._client

## Inputs
Validated private configuration from tiger.json and the gateway state directory (Path).

## Outputs
Require both installed and imported Tiger SDK version 3.9.5. Create an isolated TradeClient with an account-bound read allowlist and response checks before domain parsing. Disable dynamic domain selection, ambient credentials, SDK logging, general retries and legacy token refresh. In OAuth mode attach only the directory's read-only OAuth2Authentication, without a private key or signature fallback. OAuth renewal stays within the validated local session. No account query during construction.

## SQL schema
No SQL access.
