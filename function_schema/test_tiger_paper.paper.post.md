# test_tiger_paper.paper.post

## Inputs
Prepared SDK requests and offline broker fixtures.

## Outputs
Capture requests, require pinned endpoint and no redirects, inject controlled responses without network.

## SQL schema
No direct SQL.

An injected HTTP response replaces the normal success envelope for a specific operation, without affecting other queries.
