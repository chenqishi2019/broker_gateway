# Gateway protocol v1

## Local term confirmation

Only the Futu gateway offers a loopback-only page on port 60356. This is outside the WSS protocol. Navigation with the original run and requested mode (auto, fixed with 1–30 days, or off) only previews. Local POST requires the exact origin and host, same-site HTTP-only cookie and one-use nonce within three minutes. An isolated Settings instance checks the device, current simulation grant and enrollment again before writing. No account switch, trading action, login, or remote grant mutation is available. Use a trusted, single-user machine. If the port is occupied use the local CLI.

## Eastmoney Quant local diagnostics

[`emquant`](Emquant.md) has no device identity, account event or execution messages. The standalone probe validates synthetic data or explicitly selected local outputs. The CSV protocol does not attest to a SIMULATE environment, snapshot freshness or a live session. Never publish these records as account snapshots. Buy, sell and cancellation previews map fields in memory only. Only a matching execution report counts as a fill. A cancellation request or rejection cannot unlock funds.

## Read-only providers

The local channel inventory never enters WSS. Each adapter uses its own state directory and pairing. Tiger and MyQuant report `broker=tiger` or `broker=gmtrade`, `environment=SIMULATE`, `market=CN`, `status=paused`, `allowed_run_id=null` and only `execution_enabled=false` in the policy. Authentication errors or failed checks must not publish fabricated zero balances or holdings. No order, cancellation, reservation or expiry-verification capability is granted. Futu simulation, the dedicated tiger_paper profile and the local software fixture can use the execution protocol. Diagnostics-only channels cannot pair through an adapter.

Transport: WSS, except loopback WS in development. No redirects. Credential-free URL. JSON maximum message size 64 KiB; authentication is the first message within five seconds. IDs are strings, prices and quantities decimal strings, timestamps timezone-qualified ISO 8601 UTC.

## Dedicated Tiger PAPER profile

`broker=tiger_paper` uses a new device and state directory. Require the exact three read scopes plus `api.trade:write`, and an unfiltered account list containing exactly the configured PAPER account. No signature fallback. Credentials, OAuth scopes, and SDK error bodies stay local. Unbound and paused profiles cannot place orders. An explicit local grant for a selected SIMULATE/CN account enables the existing execution protocol, limits, reservations, and expiry checks. A read-only `tiger` cannot be upgraded by WSS.

Before placement validate the CNH equity contract, preview an LMT/DAY order with a broker sequence and `bgw:<command_id>`, and recheck the current local lease after authentication. Submit at most once. Record the confirmed global ID. Ambiguous replies remain UNKNOWN. Match history by that ID or a unique matching command marker. Never infer a fill from a placement ack or infer cancellation from absence. Before cancellation require matching active order, original terms and marker. A cancel ack is nonterminal. Compare cumulative fills and stable account reads before releasing unfilled resources. A conflicting, malformed or unsupported report blocks synchronization. See [Tiger](Tiger.md).

The MyQuant `day-activity` view is an exclusive local operation on a selected account. It never emits WSS events and cannot run concurrently with `run` for the same state directory.

## Authentication

The local CLI can extend a selected Futu SIMULATE/CN grant once with `renew --days N`. Its preview is offline. A one-time extension requires interactive confirmation and a read of the current simulation identity. A short local policy lock protects the final comparison against the confirmed policy and device, including concurrent pauses, denials or renewed pairing. The next snapshot reports the existing `authorization_expires_at` field. The binding epoch, pairing, OAuth permissions, limits and order journal are preserved.

An explicit `renew --set-term --days N --run ID` can shorten or extend an active grant. The local confirmation page and this CLI option share `set_fixed_term`. The term starts at confirmation and lasts 1–30 days. A read-only Futu SIMULATE/CN snapshot must verify account identity and the original login mode. Check the complete grant, enrollment and pairing against the local preview before that read and again under the policy lock at commit. A concurrent change requires a fresh review. Both one-time extension and fixed-term changes clear automatic enrollment for this account in the same write. Neither is a WSS command.

The local owner may opt into automatic extension at initial authorization or later with `auto-renew --enable --run ID`. The private rule defaults to off. Only the periodic sync can extend a grant. It requires a valid authenticated session, matching owner, device, exact original local policy, fresh reconciled SIMULATE/CN identity and matching broker permissions. Within 24 hours of expiry the local deadline moves forward seven days. After expiry, a verified reconnect can extend from the current time. An optional final day ends in Beijing time. Local pauses, received pause commands, HTTP 401/403 on bound CN simulation writes and explicit policy changes clear enrollment. Disabling enrollment retains the current deadline. An offline platform pause might not reach the gateway. No WSS command can enable or extend permissions.

### Renewal display

Only Futu SIMULATE/CN account snapshots report these two display fields in `policy`. A missing `auto_renew` means an older gateway or an unsupported channel. Treat that state as unknown. Ignore both fields for execution and authorization comparisons.

| `auto_renew` | `auto_renew_until` | Meaning |
| --- | --- | --- |
| `true` | `null` | Automatic extension without a final date. |
| `true` | UTC ISO 8601 timestamp | Automatic extension through the configured final Beijing calendar day. |
| `false` | `null` | No matching enrollment. This includes the last granted period after the final extension. |

The current period always ends at `authorization_expires_at`. Readiness, account synchronization and broker login are separate checks. The gateway verifies the selected account, original run, exact grant and device pairing before reporting an active setting. The private rule, grant digest, device identity and credentials stay out of account events.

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
- positions: `stock_id`, `symbol`, `qty`, `available_qty`, `avg_cost`, optional `market_value` and `unsettled_qty`. Quantities stay decimal strings.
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

## Order reservations

Only CN simulation snapshots advertise the boolean `policy.order_reservations=true`. The gateway derives it at runtime and never stores it as a grant. On other markets the gateway keeps one outstanding placement at a time. Clients without this capability retain the original single-order behavior.

Under the execution lock the gateway refreshes the account, reconciles the journal, checks remaining resources and persists the next command before broker submission. Distinct commands for the same symbol are allowed. Replaying a command ID returns the durable result without a second placement.

- `cash` and `positions[].available_qty` are the broker's net available amounts. `orders` includes active statuses 1, 2 and 3. Active order fields are `order_id`, `symbol`, `side` (1 buy, 2 sell), `qty`, `cum_qty`, `price`, `status` and `text` when provided. Manual broker orders count toward resource usage.
- Pending quantity equals ordered quantity less the latest confirmed cumulative fill. CN fills require whole shares and a finite positive `avg_fill_price` whenever `cum_qty` is positive. Incomplete reports preserve the last confirmed fill and keep the command unresolved.
- For visible buys, subtract only the amount by which pending limit value exceeds `frozen_cash`. For each stock, use the lesser of `available_qty` and `qty - unsettled_qty - visible_sell_qty`. Subtract unlisted sales separately and clamp the result to zero.
- `unsettled_qty` is a lower bound on shares unavailable independently of sell orders, between zero and `qty`. With no open local or broker sale for a security, observe `qty - available_qty`. During open sales reuse the latest clean observation by account, security and Shanghai calendar date. The gateway persists these in SQLite `meta` across restarts. If no observation exists use zero while continuing to honor `available_qty`.
- A known receipt may precede the broker order list. Reserve its remaining value or shares separately until its ID appears. Count both listed and missing buys toward the position cap. Never count pending sales as cash or free position value. Cancellation acceptance does not release resources. A confirmed terminal order releases the unfilled portion. Gross daily limits still count submitted orders unless rejected or expired.
- Unknown or interrupted commands block new placements for the account. Match the confirmed broker order ID or a unique `bgw:<command_id>` marker. Ambiguous identity or contradictory cumulative fills keep the gate closed until a consistent report arrives. Never infer a match by price or quantity and never automatically resubmit. A confirmed broker ID can still be used for a locally authorized cancellation.

Account snapshots are durably sequenced before their associated order terminal events. A change during reconciliation also emits the same account data after the changed results, including partial fills when readiness stays unchanged. UNKNOWN recovery emits a non-ready snapshot, then order results, then a ready snapshot after resolution if authorization is current. A failed post-fill sync marks the account error before reporting the known fill.

## Expired deliveries across connections

An upgraded CN simulation gateway advertises `policy.expiry_verification=true`. After reconnect, the platform may ask about an expired order or cancel command for which no result arrived. The `verify_expired` control frame contains the command ID, operation, account, run, binding epoch, original expiry and a checkpoint. It carries no price, symbol or quantity.

The client serializes checks with the execution queue after the previous connection's tasks have ended. It checks the binding, clock, synchronization and the earlier event sequence and SHA-256 hash in the same durable journal. The hash covers the event type, a colon and the canonical JSON payload with ASCII escaping, sorted keys and compact separators. Every broker mutation first records the command locally. A matching journal returns the stored result if present and reports expired only when the command never entered the ledger. A missing checkpoint or inconclusive record cannot release funds. The client never calls the broker on this path. Keep the original journal when reconnecting or renewing credentials.

Tiger login-tiger is local only. PKCE credentials and scopes never enter pairing or WSS. OAuth and legacy signature modes are mutually exclusive. The server cannot trigger login or elevate this adapter.
