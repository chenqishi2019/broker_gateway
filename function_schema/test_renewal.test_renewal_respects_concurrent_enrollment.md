# test_renewal.test_renewal_respects_concurrent_enrollment

## Inputs
Synthetic active grant and a second writer disabling automatic extension during terminal confirmation for either renew mode. Also cover a concurrent enrollment change during read-only fixed-term verification.

## Outputs
Refuse the change. Keep the prior deadline and respect the concurrent writer's enrollment change.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
