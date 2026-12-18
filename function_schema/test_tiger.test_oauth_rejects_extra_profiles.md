# test_tiger.test_oauth_rejects_extra_profiles

## Inputs
Isolated paper fixture with an additional unrelated account in the profile response.

## Outputs
Legacy signing selects the requested PAPER account. OAuth rejects the extra profile before querying assets, positions or orders.

## SQL schema
No SQL access.
