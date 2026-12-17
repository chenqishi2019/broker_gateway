# tiger._checked_response

## Inputs
Tiger OpenAPI method allowlisted by the local client and the decoded SDK response envelope.

## Outputs
Require exact integer success, a complete data object, and an explicit items list of objects for accounts, positions and open orders. Decode JSON-string data as SDK 3.9.5 does. Reject nonempty nextPageToken and malformed or missing data without exposing response details.

## SQL schema
No SQL access.
