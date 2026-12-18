# emquant_probe.main

## Inputs
Arguments from the standalone Python launcher, excluding script name.

## Outputs
Print sanitized JSON with portable ASCII escapes on redirected or legacy output. Exit 0 after valid offline verification, 1 on failed checks or cancellation, 2 on invalid usage. No credential storage or network activity.

## SQL schema
No direct SQL.
