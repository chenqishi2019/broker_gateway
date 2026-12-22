# cli.run_command

富途常驻 run 在独占锁内开启本机期限确认页。只监听 127.0.0.1，停止时关闭，不影响 WSS 协议，不支持其他渠道。无新增 SQL。

## 自动续期
设置自动续期仅修改本机设置且不登录，status 列出是否已设置、授权有效期和可选自动续期终点。不能通过 WSS 触发。 无新增 SQL。

## 本机授权续期
renew 仅走本机交互流程，预览不创建适配器，不向平台提供命令。沿用现有状态目录。 无新增 SQL。

## Inputs
Validated configuration / JSON protocol data / typed method parameters; never accept arbitrary remote Python, shell, endpoint, or credential requests. Explicit account_ref, run_id and binding_epoch for trade commands.

## Outputs
Documented return value or explicit safe exception; no credentials in logs or external events.

## Contract
Follow docs/Protocol.md and docs/Architecture_Overview_Diagram.md. Local permissions and live connection lease are mandatory before brokerage mutations. Persist command identity before mutation; UNKNOWN is never automatically resubmitted.

## SQL schema
No direct SQL; persistence is private JSON files (0600) or calls documented Store methods.

## Signature
`run_command(args)`

## 2026-12-17

channels 早于 Settings 执行，不需要配对、配置或账户。其余操作保持既有本机流程。

无直接 SQL。


## Inputs / Outputs — 2026-12-18
Run login-tiger only for an initialized tiger directory under exclusive gateway.lock. Never pair, select or enable orders.

## SQL schema
No SQL.

## Other channels
Pass the explicit local profile to login-tiger. Local day-activity requires gmtrade and a selected account reference, never emits to WSS.
