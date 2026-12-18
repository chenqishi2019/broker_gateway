# tiger._PaperTradeClient._TradeClient__fetch_data

## Inputs
SDK request before domain decoding.

## Outputs
Check account, operation and raw envelope. Allow an unfiltered accounts query for oauth2_paper only to reject multiple or real accounts. Require specific one-shot gate for mutations.

## SQL schema
No direct SQL.

Validate any echoed account, broker order sequence, and absence of attached orders before SDK transformation of execution receipts.
