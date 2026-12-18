# test_tiger_paper.test_login_paper

## Inputs
Explicit local opt-in and offline verified PAPER profile.

## Outputs
Write only private paper profile on successful verification. Never grant a run at login.

## SQL schema
No direct SQL.

Use an isolated candidate grant, check only verified login replaces existing private store.
