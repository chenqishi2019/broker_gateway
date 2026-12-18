# _sdk_files.file_status

## Signature
`file_status(path: Path, size: int, sha256: str) -> str`

## Inputs
Explicit local path and pinned byte length and digest of a public issuer distribution. No credentials, URLs or remote inputs. The standalone Windows installer probe first rejects non-local paths and reparse points.

## Outputs
Return `verified`, `missing`, `mismatch` or `unreadable`. Read only regular files of the expected size, in bounded chunks. Reject reparse points, symlinks and changed file identity or metadata through the end of verification, using binary descriptors on Windows. No executable imports or local path disclosures.

## SQL schema
No SQL.
