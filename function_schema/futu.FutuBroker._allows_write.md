# FutuBroker._allows_write

## Inputs
Local selected policy and cancel flag. Check the scopes of the current OAuth token.

## Outputs
Boolean. Standard grants require trade:write plus trade:read for placements. Explicit CN simulation grants require the exact local selection, numeric account, derived reference, run, SIMULATE/CN and quote-only login. A paused, denied or expired placement cannot be sent. Cancellation of a known order remains available to the original run. The execution engine checks the current lease and command before sending.

## SQL schema
No SQL. Reads private local policy only.
