# _sdk_files.file_status

## Signature
`file_status(path: Path, size: int, sha256: str) -> str`

## Inputs
Explicit local path and pinned byte length and digest of a public issuer distribution. No credentials, URLs or remote inputs.

## Outputs
Return `verified`, `missing`, `mismatch` or `unreadable`. Read only regular files of the expected size, in bounded chunks. No following final symlinks, executable imports or local path disclosures.

## SQL schema
No SQL.
