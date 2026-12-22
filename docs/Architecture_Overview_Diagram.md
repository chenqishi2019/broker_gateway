# Architecture Overview

```text
实盘页的调整期限链接 → 127.0.0.1:60356 本机预览 → 用户确认 POST
  → term_change 核对原授权、原配对、原续期设置 → 本机 policy_lock
  → 固定期限 / 自动续期开关 → 下一次账户快照 → 平台只读展示
```

`channels` reports local prerequisites independently of account state. Only the explicit adapter list can initialize. Each provider uses separate credentials, configuration, ledger and device pairing. See [channel guide](Channels.md).

```text
CLI channels → local SDK metadata or file verification (no authentication)
  ├─ channels --broker gmtrade → disposable Linux native library check (network blocked)
  ├─ emquant → [separate owner-run scripts/emquant_probe.py, never WSS]
  │    ├─ --demo → synthetic buy/sell/cancel field checks → partial fill and cancellation snapshots
  │    ├─ --installer → local binary size and SHA-256 only
  │    └─ selected output folder → stable reads of four CSVs → reconcile → local summary or details
  └─ scripts/qmt_probe.py → standalone Windows metadata and SDK hashes only
CLI init → Settings → make_broker
  ├─ futu → simulation execution path below
  ├─ tiger_paper → dedicated OAuth → sole PAPER check → simulation execution path
  ├─ tiger / gmtrade → read-only account verification → paused snapshot → WSS
  └─ mock → local integration fixtures
```

```text
平台 WSS → 首帧配对或设备令牌认证 → GatewayClient
                                   ├─ 心跳/租约监视 → 失联关闭执行闸门
                                   ├─ 持久事件 outbox → 顺序确认/续传
                                   └─ 受限命令 → ExecutionEngine
                                                  ├─ 本地账户/run/代次/限额
                                                  ├─ SQLite 订单去重与 UNKNOWN
                                                  ├─ 沪深模拟每笔下单前加锁
                                                  │   → 刷新资金、持仓、委托
                                                  │   → 按委托编号或唯一备注对账
                                                  │   → SQLite meta 记录沪深账户当日各股不可卖数量
                                                  │   → 核对剩余现金、可卖股数和持仓限额
                                                  ├─ TigerPaperBroker → 预览、单次委托、历史对账
                                                  └─ FutuBroker（仅模拟）
                                                       ↔ 富途官方 HTTP API
本地 day-activity → 独占目录锁 → 掘金当日委托、逐笔成交（不传平台）
本地 login-tiger --paper-trading → 临时凭证 → 唯一 PAPER 核验 → 独立模拟授权目录
本地 login-tiger → 老虎 OAuth PKCE → 本机只读凭证 → 校验 PAPER → 查询（不开放委托）
本地 login-futu → 富途 WebAPI OAuth PKCE → 本机凭证 → 模拟查询、下单、撤单
本地 auto-renew → 富途沪深模拟账户、运行、授权与配对核验
                ├─ 周期对账通过后检查本机续期条件 → 仅更新本期截止时间
                └─ 账户快照 → WSS 只回报续期开关与可选最终期限，平台只读
本地 doctor → 模拟账户查询 → 当前凭证的权限摘要（仅本机）
本地 select-account → 选择同步账户，默认禁止新委托
本地 authorize --enable-trading → 核对账户、运行、标的、限额、期限
    ├─ 老虎模拟交易 → 仅限已选 tiger_paper 账户和独立授权
    ├─ 富途默认 → 同时检查 trade:read 和 trade:write
    └─ 加 --futu-cn-simulate → 已选沪深模拟账户，限 quote:read 和可选 quote:write
                             → 模拟写请求遇 401/403 时暂停新单，报告 auth_required
本地 renew --preview → 离线预览已有授权与各项期限
本地 auto-renew 或 authorize --auto-renew → 绑定本人设备、账户及原授权的本机配置
    └─ 常驻同步 → 账户核对及委托对账 → 本机短锁内复核身份、租约及原范围
              → 剩余一天内延长七天，受可选截止日约束 → 重新同步
本地 renew → 终端确认 → 富途沪深模拟身份与原权限核对 → 只延长授权，关闭原自动续期
本地 renew --set-term 或本机确认页 → set_fixed_term → 原账户只读同步
    └─ 短锁内复核原绑定、期限、续期设置和配对 → 按确认时刻设定 1–30 天并关闭自动续期
本地 CLI → 选择账户/授权运行/暂停 → 私有配置文件
MockBroker → 仅本地软件测试（不能当作券商模拟）
```

沪深模拟账户在快照中声明 `policy.order_reservations=true`，本地配置和授权范围保持不变。网关按券商可用量和挂单剩余量检查每笔委托，补足尚未体现的冻结。已受理的买单同时占用持仓额度。撤单确认前维持预留。结果不明时阻止新单，待对账确认后恢复。对账结果发生变化时，在结果事件后补发一致的账户快照。详见[挂单与额度计算](Protocol.md#order-reservations)。

券商凭证与平台设备凭证独立。事件不含凭证、OAuth 范围、本机沪深模拟开关或写请求被拒标记。平台不能通过命令开启本机授权。实际 HTTP 写请求在 OAuth 刷新完成后再次检查账户对应的模拟接口、本地许可、有效期和平台连接租约。可读取的数据继续同步和对账。已有券商委托不因断线或暂停自动撤销。

运行平台限定 Linux/macOS；初始化和私有文件读写先校验平台，再以 POSIX 0600/0700 保存凭证。Windows 未实现 ACL 隔离，明确拒绝而不写秘密。新委托要求同步完成和本地新单授权有效；撤销已知本地订单只要求有效连接及当前账户/run/代次匹配，暂停或新单授权到期不阻挡减险撤单。

平台重启时，已配对网关的 WebSocket 握手若遇 HTTP 500、502、503 或 504，客户端关闭执行闸门，在原地址退避重连。其他 HTTP 拒绝和重定向停止重连。恢复身份验证和账户同步前不放行新委托。详见 [握手中断处理](Protocol.md#interrupted-upgrades)。

On reconnect, a verify_expired control frame follows the local execution queue to a journal-only check. It can emit a recorded result or a verified non-delivery event. This branch has no broker call. See [Protocol](Protocol.md#expired-deliveries-across-connections).
