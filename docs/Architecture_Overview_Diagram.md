# Architecture Overview

```text
平台 WSS → 首帧配对或设备令牌认证 → GatewayClient
                                   ├─ 心跳/租约监视 → 失联关闭执行闸门
                                   ├─ 持久事件 outbox → 顺序确认/续传
                                   └─ 受限命令 → ExecutionEngine
                                                  ├─ 本地账户/run/代次/限额
                                                  ├─ SQLite 订单去重与 UNKNOWN
                                                  └─ FutuBroker（仅模拟）
                                                       ↔ 富途官方 HTTP API
本地 login-futu → 富途 WebAPI OAuth PKCE → 本机凭证 → 模拟查询、下单、撤单
本地 doctor → 模拟账户查询 → 当前凭证的权限摘要（仅本机）
本地 select-account → 选择同步账户，默认禁止新委托
本地 authorize --enable-trading → 核对账户、运行、标的、限额、期限
    ├─ 默认 → 同时检查 trade:read 和 trade:write
    └─ 加 --futu-cn-simulate → 已选沪深模拟账户，限 quote:read 和可选 quote:write
                             → 模拟写请求遇 401/403 时暂停新单，报告 auth_required
本地 CLI → 选择账户/授权运行/暂停 → 私有配置文件
MockBroker → 仅本地软件测试（不能当作券商模拟）
```

券商凭证与平台设备凭证独立。事件不含凭证、OAuth 范围、本机沪深模拟开关或写请求被拒标记。平台不能通过命令开启本机授权。实际 HTTP 写请求在 OAuth 刷新完成后再次检查账户对应的模拟接口、本地许可、有效期和平台连接租约。可读取的数据继续同步和对账。已有券商委托不因断线或暂停自动撤销。

运行平台限定 Linux/macOS；初始化和私有文件读写先校验平台，再以 POSIX 0600/0700 保存凭证。Windows 未实现 ACL 隔离，明确拒绝而不写秘密。新委托要求同步完成和本地新单授权有效；撤销已知本地订单只要求有效连接及当前账户/run/代次匹配，暂停或新单授权到期不阻挡减险撤单。

平台重启时，已配对网关的 WebSocket 握手若遇 HTTP 500、502、503 或 504，客户端关闭执行闸门，在原地址退避重连。其他 HTTP 拒绝和重定向停止重连。恢复身份验证和账户同步前不放行新委托。详见 [握手中断处理](Protocol.md#interrupted-upgrades)。
