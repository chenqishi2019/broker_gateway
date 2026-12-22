# cn_simulation_response
模拟 403 到达前，先模拟同一授权到期日延长。仅更改临时配置，无新增 SQL。

## Inputs
HTTPX mock request with the test access token. Simulated writes use order_id 987 and optional HTTP denial for placement.

## Outputs
Reuse the synthetic read responses and record only test mutations. No outbound network.

## SQL schema
None.
