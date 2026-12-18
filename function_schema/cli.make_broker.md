# cli.make_broker

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`make_broker(settings: Settings)`

## 2026-12-17

按本机白名单显式构造富途、本机测试、老虎或掘金仿真对象。拒绝未知配置，按需导入独立只读适配器。

无直接 SQL。

## Tiger PAPER
Only the dedicated tiger_paper profile constructs TigerPaperBroker.
