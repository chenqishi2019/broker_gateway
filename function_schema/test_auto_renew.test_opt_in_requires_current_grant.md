# test_auto_renew.test_opt_in_requires_current_grant

## Inputs
Expired synthetic grant or a disabled trading switch.

## Outputs
Refuse enrollment. No prompts, broker calls or changes to the prior grant.

## SQL schema
Temporary Settings JSON per src/broker_gateway/config.py. If using the gateway fixture, it creates a test-only database as documented in test_auto_renew.gateway.md. No direct SQL.
