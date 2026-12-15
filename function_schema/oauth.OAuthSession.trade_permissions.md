# OAuthSession.trade_permissions(self)

## Inputs
Local Futu OAuth session. Use the permissions of the token obtained for the last request. No account query, login or broker mutation.

## Outputs
Local diagnostic dictionary. `quote_read`, `quote_write`, `trade_read` and `trade_write` are exact scope membership booleans or null when unknown. `account_scope` is all_authorized, specified, or unspecified. No token, account ID or raw scope may be returned. None of these values proves isolation to simulation accounts or determines observed read access.

## SQL schema
None. Reads the session's in-memory scope only.
