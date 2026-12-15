# Futu WebAPI adapter evidence

Verified from official documentation on 2026-12-12. This implementation targets the HTTP WebAPI, not the OpenD SDK.

| Operation | Method and path | Mapping |
|---|---|---|
| OAuth public client | POST `/oauth2/register` | localhost:60355 callback, PKCE S256, no client secret |
| Authorization | GET `/oauth2/authorize/confirm` | client_id, challenge, redirect_uri, response_type, random state |
| Token/refresh | POST `/oauth2/token`, form body | authorization_code or refresh_token; default access 7200s, refresh 14 days and not rotated |
| Account list | GET `/api/v1.0/sim-trade/accounts` | data.accounts, account_id as full string; market_id 1 HK / 3 CN / 100 US |
| Cash | GET `/api/v1.0/sim-trade/{acc_id}/cash-info` | balance minus hold as available cash; max_power_long not used |
| Positions | GET `/api/v1.0/sim-trade/{acc_id}/positions?market=...` | qty, qty_avbl, cost_price, mv |
| Today orders | GET `/api/v1.0/sim-trade/{acc_id}/orders?market=...` | order_id, status, cum_qty, avg_fill_price, text |
| History | GET `/api/v1.0/sim-trade/{acc_id}/history-orders` | market, time_begin/time_end Unix microseconds; page_size, top-level pagination.next_key/has_more |
| Limit order | POST `/api/v1.0/sim-trade/{acc_id}/orders` | market, symbol, order_type=1, order_side=1/2, qty and price strings, text marker |
| Cancel | POST `/api/v1.0/sim-trade/{acc_id}/orders/{order_id}/cancel` | body.market; response only acknowledges cancellation request |

Order status: 1 pending, 2 submitted, 3 partial, 4 filled, 5 cancelled, 6 rejected, 7 partial/cancelled. Position market and order market are different enum domains; the adapter uses the selected account's market_id for requests. The account listing is rechecked during every snapshot; no real account routes exist in this adapter.

### Consent and discovery

The local `doctor` command separates the outcome of a simulation account lookup from the scopes returned by OAuth. The [OAuth guide](https://open.futunn.com/zh-cn/api/overview/getting-started) defines space-separated labels. Use exact matches for `quote:read`, `quote:write` (watchlist edits), `trade:read` and `trade:write`. Omitted or empty scopes give unknown values. Never expose account selectors or raw scopes. On 2026-12-15 we observed a successful simulation account query even though the locally recorded grant listed only quote permissions. This cannot establish the right to place simulation orders.

For a new local trading grant the gateway requires both trading scopes, including the [simulation order permission](https://open.futunn.com/zh-cn/api/sim-trade/input-order). The user must separately verify the scope of covered accounts on the official consent page. Never assume that the availability of a simulation account or an omitted account selector isolates write access to that account.

The [Futu authorization FAQ](https://open.futunn.com/zh-cn/api/qa/common) describes selecting unified accounts at consent. A read scope limits permitted operations. It does not isolate paper accounts. Stop a simulation-only trial if consent includes real accounts or the scope is unclear. After consent, [the simulation account endpoint](https://open.futunn.com/zh-cn/api/sim-trade/account-list) uses `trade:read` and the logged-in identity. It takes no account ID. `market_id=3` denotes A shares. The local adapter filters supported markets, so an empty local list need not imply an empty response from Futu.

When an enabled account loses its trading scopes, its fresh cash, positions and orders continue to reconcile. The snapshot reports `auth_required` and the execution engine withdraws new-order readiness. A pending unknown result still takes precedence. After refresh, the HTTP adapter checks the scopes of the actual token before sending an order or cancellation. A known-order cancellation still needs broker write access even if local new-order permission is paused.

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
