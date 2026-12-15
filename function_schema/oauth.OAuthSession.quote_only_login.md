# OAuthSession.quote_only_login

## Inputs
Last token's parsed scopes, updated by access_token.

## Outputs
True only for exactly quote:read with optional quote:write. Unknown or additional scopes fail. This identifies the login profile, never an order grant.

## SQL schema
No SQL. In memory only.
