# tiger._checked_response

## Inputs
Allowlisted SDK method, response envelope, optional paper trading mode.

## Outputs
Enforce shaped success and validate raw PAPER orders before SDK status conversion. Only paginated historical orders may have an inner nextPageToken.

## SQL schema
No direct SQL.

In trading mode reject incomplete, scaled, negative or contradictory position and valuation fields before SDK conversion. Treat only documented parameter and permission gate failures as definite refusals of writes.
