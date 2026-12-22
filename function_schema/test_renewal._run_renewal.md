# test_renewal._run_renewal
Use a patched interactive output unless testing redirection. Temporary files only.

## Inputs
Temporary state directory, capture fixture, optional day count and additional renew command arguments.

## Outputs
Parse and invoke the local CLI with the supplied term (default seven days). Assert output omits account number and credentials on both success and failure.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
