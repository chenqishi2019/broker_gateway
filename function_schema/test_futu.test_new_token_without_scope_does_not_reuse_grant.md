# test_new_token_without_scope_does_not_reuse_grant

## Inputs
Temporary settings with a fake earlier grant and a fresh token response without a scope.

## Outputs
Both refresh and new login must report unknown permissions when scopes are missing.

## SQL schema
None.
