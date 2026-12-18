# test_tiger_paper.test_business_error

## Inputs
Offline raw response with documented front-door rejection or ambiguous PAPER backend error.

## Outputs
Treat only unambiguous parameter and permission errors as rejections, never unknowns as rejections. No retry.

## SQL schema
No direct SQL.

Inject only the placement response and count actual attempted mutations.
