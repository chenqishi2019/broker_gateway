# Futu WebAPI adapter evidence

HTTP WebAPI mappings reviewed on 2026-12-12. The 2026-12-15 simulation check below used the same WebAPI OAuth session as the gateway. OpenD is a separate client.

| Operation | Method and path | Mapping |
|---|---|---|
| OAuth public client | POST `/oauth2/register` | localhost:60355 callback, PKCE S256, no client secret |
| Authorization | GET `/oauth2/authorize/confirm` | client_id, challenge, redirect_uri, response_type, random state |
| Token/refresh | POST `/oauth2/token`, form body | authorization_code or refresh_token; default access 7200s, refresh 14 days and not rotated |
| Account list | GET `/api/v1.0/sim-trade/accounts` | data.accounts, account_id as full string; market_id 1 HK / 3 CN / 100 US |
| Cash | GET `/api/v1.0/sim-trade/{acc_id}/cash-info` | balance minus hold as available cash; max_power_long not used |
| Positions | GET `/api/v1.0/sim-trade/{acc_id}/positions?market=...` | qty, qty_avbl, cost_price, mv |
| Today orders | GET `/api/v1.0/sim-trade/{acc_id}/orders?market=...` | order_id, status, symbol, side (1 buy, 2 sell), qty, price, cum_qty, avg_fill_price, text |
| History | GET `/api/v1.0/sim-trade/{acc_id}/history-orders` | market, time_begin/time_end Unix microseconds; page_size, top-level pagination.next_key/has_more |
| Limit order | POST `/api/v1.0/sim-trade/{acc_id}/orders` | market, symbol, order_type=1, order_side=1/2, qty and price strings, text marker |
| Cancel | POST `/api/v1.0/sim-trade/{acc_id}/orders/{order_id}/cancel` | body.market; response only acknowledges cancellation request |

Order status: 1 pending, 2 submitted, 3 partial, 4 filled, 5 cancelled, 6 rejected, 7 partial/cancelled. Position market and order market are different enum domains; the adapter uses the selected account's market_id for requests. The account listing is rechecked during every snapshot; no real account routes exist in this adapter.

Simulation write receipts require a positive numeric order ID matching the cancellation route. A cancel receipt must identify the target order. Missing or mismatched receipts become UNKNOWN. Overlapping current and historical reports are counted once by order ID. If their status, identity, quantities or nonzero-fill average prices disagree, reconciliation waits for a consistent read. For CN simulation, a cumulative fill must be an integer number of shares, with a finite positive average price whenever shares have traded. See [order reservations](Protocol.md#order-reservations).

### Consent and discovery

The local `doctor` command reports the simulation lookup result separately from the [OAuth scopes](https://open.futunn.com/zh-cn/api/overview/getting-started). The gateway matches space-separated scopes exactly. Omitted or empty scopes give unknown values. Keep token contents, account selectors and scope details local.

The [authorization FAQ](https://open.futunn.com/zh-cn/api/qa/common) describes unified accounts on the consent page. Do not select a real account to obtain simulation access. The [simulation account list](https://open.futunn.com/zh-cn/api/sim-trade/account-list) uses the logged-in identity and takes no account ID. The adapter filters supported markets. A local empty list may reflect this filter. A shares use `market_id=3`.

Futu documents `trade:read` for the account list and `trade:write` for [submission](https://open.futunn.com/zh-cn/api/sim-trade/input-order) and [cancellation](https://open.futunn.com/zh-cn/api/sim-trade/cancel-order). On 2026-12-15 an owner-approved, standalone test used the gateway's existing WebAPI Bearer authorization for a matched CN simulation account. The login reported only `quote:read` and `quote:write` (watchlist edits). Lookup succeeded. One limit order and its cancellation returned HTTP 200 and `ret_code=0` with matching order IDs. Two reads confirmed status 5 and zero fills. This observation applies to that session and account. It establishes neither future access nor the safety of treating a token as read-only.

### Local execution policy

Local automatic renewal applies only to previously approved Futu mainland simulation grants. During periodic sync the gateway checks the login mode again. A rejected write (HTTP 401 or 403) pauses a bound CN simulation grant in either login mode and removes its renewal setting. The broker's own [OAuth refresh lifetime](https://open.futunn.com/zh-cn/api/overview/getting-started) remains independent.

- Existing grants, other markets and the default `authorize --enable-trading` path require both trading scopes for new orders. Known-order cancellation on this path requires `trade:write`.
- Adding `--futu-cn-simulate` locally requires an exact match to an already selected Futu `SIMULATE/CN` account and a login containing only `quote:read`, optionally with `quote:write`. Extra scopes, account selectors and missing scopes fail this check. The grant permits only the matched account's simulation order and cancellation endpoints. The configured run, expiry, symbol list, limits and command checks remain in force.
- Recheck the current token after refresh and before each write. A denied write (HTTP 401 or 403) in this explicit CN mode pauses new orders until local reauthorization. Never retry the submission automatically. Continue reconciliation when reads succeed. A known-order cancellation can still be requested subject to broker authentication, current identity and command checks. A pending unknown result takes precedence over readiness.

Official sources:

- https://open.futunn.com/zh-cn/api/overview/getting-started
- https://open.futunn.com/zh-cn/api/sim-trade/account-list
- https://open.futunn.com/zh-cn/api/sim-trade/cash-info
- https://open.futunn.com/zh-cn/api/sim-trade/position-list
- https://open.futunn.com/zh-cn/api/sim-trade/order-list
- https://open.futunn.com/zh-cn/api/sim-trade/history-order-list
- https://open.futunn.com/zh-cn/api/sim-trade/input-order
- https://open.futunn.com/zh-cn/api/sim-trade/cancel-order

Tests verify mapping with fixtures; they do not establish eligibility, account availability or broker sandbox execution success. The user's actual account must be locally authorized and accepted before a brokerage demonstration is described as operational.
