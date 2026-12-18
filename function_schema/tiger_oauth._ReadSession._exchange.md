# tiger_oauth._ReadSession._exchange

## Inputs
SDK authorization-code or refresh form, requested scope and registered client ID.

## Outputs
Post without redirects to validated token endpoint, check actual returned scope before SDK fallback and validate token before storage. Never expose server errors.

## SQL schema
No SQL.
