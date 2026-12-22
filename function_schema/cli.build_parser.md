# cli.build_parser
authorize 支持 --auto-renew 和可选 --until YYYY-MM-DD，未选自动续期时拒绝 --until。无 SQL。

## 自动续期
新增 auto-renew --run ID (--enable [--until YYYY-MM-DD] | --disable)。仅本机命令。 无新增 SQL。

## 本机授权续期
增加本机 renew --days N [--run ID] [--preview]。不接受切换账户、调整范围或跳过确认的参数。 无新增 SQL。
显式 renew --set-term --days N --run ID [--preview] 可按当前时间重设有效授权的固定期限并关闭该运行的自动续期。renew 参数须完整拼写，未提供 --set-term 时仍仅延长。

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Local authorize accepts an optional --futu-cn-simulate flag in addition to the required --enable-trading. No other command accepts that flag.
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`build_parser()`

## 2026-12-17

新增 channels [--broker NAME] 离线预检，init 仅接受已有适配器，默认 futu。

无直接 SQL。


## Inputs / Outputs — 2026-12-18
Add login-tiger with no account or token arguments.

## SQL schema
No SQL.

## Other channels
Add tiger_paper, explicit login-tiger --paper-trading, and local day-activity --account for gmtrade.
