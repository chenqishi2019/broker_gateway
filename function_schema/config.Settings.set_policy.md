# config.Settings.set_policy

## 自动续期
显式修改授权、重选、暂停或写请求被拒后，原账户自动续期配置在同一短锁下移除。自动续期自身仅更新原期限与对应授权摘要。 无新增 SQL。

## 本机授权续期
对本机策略的重新加载、替换和保存放在同一短锁内，避免并发写入覆盖续期或暂停。 无新增 SQL。

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`Settings.set_policy(self, account_ref: str, value: dict)`
