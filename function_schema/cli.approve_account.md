# cli.approve_account
仅对已选择、已配对的富途沪深模拟账户支持 --auto-renew，在本机锁内原子保存明确授权与续期设置。其余命令无变化。无新增 SQL。

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Require one exact account match. Standard Futu authorization checks trade:read and trade:write after listing simulation accounts. Explicit --futu-cn-simulate requires an already selected, matching SIMULATE/CN account from Futu market 3 with a quote-only login. Store futu_cn_simulate=true locally for that grant only. Keep previous policies on failures. A successful local authorize clears a previous broker denial. Read-only selection never enables new orders.
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`approve_account(settings: Settings, args, broker)`

## 2026-12-17

只读渠道只允许 select-account，同一账户必须符合配置的模拟渠道。authorize 在访问券商前拒绝。

无直接 SQL。

## Tiger PAPER
Require an already selected exact SIMULATE/CN identity in the dedicated tiger_paper profile and explicit nonempty local run grant. Original tiger remains read only.
