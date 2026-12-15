# test_doctor_scope_and_local_authorization

## Inputs
Temporary settings, fake Futu permissions and mocked transport. No real API or accounts.

## Outputs
Assert the diagnostic only exposes scope flags, read-only selection works and a missing write grant cannot enable execution. Confirm read and write grants still support the local approval flow.

## SQL schema
None.
