# test_write_without_read_only_permits_cancellation(tmp_path)

## Inputs
Temporary settings with a synthetic write-only OAuth grant and HTTPX MockTransport.

## Outputs
Verify the adapter refuses placement while it cannot verify read access, and submits only the requested cancellation.

## SQL schema
None.
