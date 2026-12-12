# test_transport.test_renew_pairing_uses_stable_owner_and_preserves_state

## Inputs
Temporary Settings/Store and loopback-only fake pairing server. Fake tokens and owner display metadata.

## Outputs
Same owner.id and gateway_id renewal succeeds despite changed display email, preserving account policy and event ledger. Changed owner/device rejects without overwriting credentials.

## SQL schema
Temporary Store.events seq/event_type/payload_json/acknowledged only; table source store.Store.__init__ contract.

## Signature
`test_renew_pairing_uses_stable_owner_and_preserves_state(local_engine)`
