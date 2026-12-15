# test_cn_simulation_rejects_changed_identity

## Inputs
Temporary settings with an explicitly authorized CN simulation account. Vary the local policy passed to the adapter, mutation route and OAuth grant.

## Outputs
Reject placements and cancellations for an altered environment or broker account, a mismatched POST route, or a token changed after snapshot. No mutations may leave the adapter.

## SQL schema
None.
