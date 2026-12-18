# emquant_files._local_path

## Inputs
An explicit absolute account subdirectory or installer path (Path).

## Outputs
Reject traversal, UNC, alternate streams, nonlocal Windows drives, symlinks and reparse points before opening user files. Raise a path-free GatewayError.

## SQL schema
No direct SQL.
