# emquant_files.inspect_exports

## Inputs
Path of one local account output subdirectory whose name is the account_id.

## Outputs
Read only the four required tables twice. Compare content and file modification times, retry brief changes or inconsistent reports a bounded number of times. Return parsed private snapshot plus oldest/newest file times. Never signal a connected or simulated account.

## SQL schema
No direct SQL.
