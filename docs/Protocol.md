# Gateway protocol v1

Transport: WSS, except loopback WS in development. No redirects. Credential-free URL. JSON maximum message size 64 KiB; authentication is the first message within five seconds. IDs are strings, prices and quantities decimal strings, timestamps timezone-qualified ISO 8601 UTC.

## Authentication

The Futu CLI checks the WebAPI login used for simulation queries before accepting a local execution grant. Device pairing does not grant trading authority. Only the owner can add `--futu-cn-simulate` to a local authorization for a previously selected CN simulation account. See [local execution policy](Futu_WebAPI_Contract.md#local-execution-policy). The WSS interface has no command to set this option. OAuth scopes, OAuth account selectors, local diagnostics and the policy fields `futu_cn_simulate` and `futu_write_denied` stay local and must be excluded from events and command results.

- Client: `{"type":"pair","protocol":1,"code":"<one-time-code>","name":"device"}`.
- Server: `{"type":"paired","gateway_id":"...","device_token":"...","expires_at":"...","owner":{...}}`.
- Client stores credentials durably, then sends `{"type":"pair_ack"}`.
- Server: `{"type":"ready","session_id":"...","heartbeat_interval":20,"lease_seconds":60,"last_event_seq":0}`.
- Later connections: `{"type":"resume","protocol":1,"gateway_id":"...","device_token":"..."}`, followed by ready.
- Error: `{"type":"error","code":"revoked|authentication_failed|...","message":"safe description"}`. Authentication failures stop retries.

The device token is bound to the configured exact URL, never sent to a redirect. Renewal compares the stable integer owner.id; masked display email may change. Existing local owner and gateway_id cannot be changed by renewal. Generate the new one-time code for the existing gateway_id. Renewal preserves all command/event history and local account policy; a genuinely new device uses a separate state directory. An incomplete pairing must be repeated with a new one-time code for the same device.

## Interrupted upgrades

An already paired gateway may receive HTTP 500, 502, 503 or 504 during a platform restart. The run loop disables execution and uses the existing reconnect delay (1, 2, 4, 8, 16, then 30 seconds plus jitter) at the original URL. A successful upgrade requires the usual resume handshake and account sync. Other HTTP rejections and redirects stop the loop. Recovery never retries a pairing code or places an order.

## Heartbeat and events

- Client heartbeat: `{"type":"heartbeat","sequence":1,"broker_status":"ready|syncing|auth_required|error"}`; server replies `heartbeat_ack`.
- Client event: `{"type":"event","seq":1,"event_type":"account_snapshot","payload":{...}}`; server replies `{"type":"event_ack","seq":1}`.
- Event sequence is a durable monotonically increasing SQLite integer. Server's `last_event_seq` is authoritative for resumption; all retained events after it replay sequentially. Client sends one unacknowledged event at a time. A server cursor ahead of the local ledger requires recovery, never silent reset.
- account_snapshot: `account_ref, broker_account_id, broker, environment="SIMULATE", market, cash, cash_balance, frozen_cash, positions, orders, as_of, allowed_run_id, binding_epoch, policy, status`.
- positions: `stock_id`, `symbol`, `qty`, `available_qty`, `avg_cost`, optional `market_value`. Broker fields stay decimal strings.
- account_status: `account_ref,status` records authorization/query failure without claiming old holdings are current.
- Only explicitly selected accounts are uploaded. A selected account may be read-only (`allowed_run_id=null,execution_enabled=false`).
- A Futu account can upload fresh data and reconcile orders while new orders are disabled. An active grant must still match its local login requirements. The adapter checks the current token again before each mutation. In the explicit CN mode, a broker HTTP 401 or 403 on a write pauses new submissions until local reauthorization. A successful subsequent read cannot reopen execution. Known-order cancellation remains subject to authentication and identity checks.

## Commands

`{"type":"command","command_id":"stable-id","run_id":"...","account_ref":"...","binding_epoch":2,"expires_at":"...","operation":"place_order","payload":{...}}`

- place_order payload: symbol (SH/SZ/HK/US prefix or JoinQuant equity code), side BUY/SELL, quantity, limit_price.
- cancel_order payload: client_order_id of a prior local place_order from the same run/account. Arbitrary account-wide cancellation is not accepted.
- get_account_snapshot (alias sync_account), list_orders, get_order: read only, still scoped to locally authorized run/account. get_order takes the same client_order_id identity used by cancel_order.
- pause_new_orders: immediately persist execution_enabled=false for the matching run before queued commands proceed; no remote resume.
- Result event `command_result`: `command_id,status,order_id?,result?,error?`; status is accepted/rejected/unknown/filled/cancelled/expired.
- A successful cancel request remains accepted until brokerage order state confirms a terminal result. Partial cancellation retains `result.filled_qty`, `avg_fill_price`, `partial=true` and `cumulative_fills_only=true`.
- A duplicate command with different content is rejected as a protocol conflict; the original result remains intact.

Unknown/submitting/working orders block new place orders for the same account in this MVP. Reconciliation matches exact broker order ID or the uniquely attached `bgw:<command_id>` marker; multiple/no matches remain unresolved. No claim of end-to-end exactly-once is made for a broker without request idempotency.

Account snapshots are durably sequenced before their associated order terminal events. UNKNOWN recovery emits a non-ready snapshot, then order results, then a ready snapshot after resolution. A failed post-fill sync marks the account error before reporting the known fill.
