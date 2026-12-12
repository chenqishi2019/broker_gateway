# Gateway maintenance notes

- 2026-12-12: Architecture and wire contract are docs/Architecture_Overview_Diagram.md and docs/Protocol.md. The platform uses user-owned outbound WSS, one-time pairing and per-device reconnect tokens. Futu is the documented HTTP WebAPI simulation adapter, not OpenD; official field mappings are docs/Futu_WebAPI_Contract.md. No real broker account validation or trades were performed during implementation.
- Local select-account is read-only. First authorize changes binding_epoch 1→2; same-run pause/reauthorize keeps it. Unknown/working orders block new orders; cancellations retain cumulative partial fill quantities. Platform pause cannot resume locally disabled trading.

- 2026-12-12: Validation: 34 local behavior tests plus the platform real FastAPI/uvicorn integration test passed with isolated Mock data (pair/resume, heartbeat, snapshot/order result ordering, duplicate command, revoke). Pair renewal uses owner.id and the original gateway_id, preserving command/event history. Never clear ledger.db to repair UNKNOWN or cursor mismatch.

- 2026-12-12 review correction: Runtime support is Linux/macOS only. POSIX chmod/fchmod does not establish Windows credential ACL isolation; reject unsupported OS before private IO rather than advertising unverified Windows support (README and config.ensure_supported_platform). Cancellation of known local orders remains available when new-order authority is paused/expired or account synchronization is unavailable; connection, identity and TTL checks still apply.

- 2026-12-12: Platform navigation is “券商账户” (`/gateways`), with the four-step account onboarding guide at `/gateways?setup=1`; create/start/stop broker runs in “实盘” at `/live?channel=broker`. Follow the account setup and read-only-to-execution sections in [README.md](README.md); preserve existing paired-device identity and require separate local trading authorization.
