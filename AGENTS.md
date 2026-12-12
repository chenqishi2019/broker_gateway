# Repository rules

This repository is the user-owned gateway, separate from quant_research. Keep broker credentials local. Only simulation is implemented in v0.1; do not enable real trading implicitly.

Before changing any function, read and update its function_schema/<file-prefix>.<function>.md contract. Document SQL table/field access and schema source before SQL changes. Keep docs/Architecture_Overview_Diagram.md and docs/Protocol.md in sync.

External interfaces must follow the documented broker contract in docs/Futu_WebAPI_Contract.md. If behavior or fields are unknown, verify official documentation; never guess transaction calls. Tests live under tests/ and use isolated fake broker/HTTP/WebSocket fixtures. Do not access a real account or send a test order without explicit account-owner authorization.

Never log/read out credentials, disable TLS validation, blindly retry UNKNOWN submissions, broaden local permissions remotely or share one device credential across machines. Use local virtual environments. Production source updates are git pull --ff-only in the target checkout, never scp overwrites or direct production edits.
