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
本地 CLI → 用户券商 PKCE 授权 → 私有 OAuth 文件
本地 doctor → 模拟账户查询 → 当前凭证的权限摘要（仅本机）
本地 authorize → 富途查询及写权限检查 → 运行授权及限额
富途模拟账户同步 → 本地已开启但交易权限缺失 → 继续对账并报告 auth_required
本地 CLI → 选择账户/授权运行/暂停 → 私有配置文件
MockBroker → 仅本地软件测试（不能当作券商模拟）
```

券商凭证与平台设备凭证独立，均不经事件上传。命令不具备任意代码、Shell、URL 或文件读取能力。实际 HTTP 写请求在 OAuth 刷新完成后再次检查本地许可、有效期和平台连接租约。已有券商委托不因断线或暂停自动撤销。

运行平台限定 Linux/macOS；初始化和私有文件读写先校验平台，再以 POSIX 0600/0700 保存凭证。Windows 未实现 ACL 隔离，明确拒绝而不写秘密。新委托要求同步完成和本地新单授权有效；撤销已知本地订单只要求有效连接及当前账户/run/代次匹配，暂停或新单授权到期不阻挡减险撤单。

平台重启时，已配对网关的 WebSocket 握手若遇 HTTP 500、502、503 或 504，客户端关闭执行闸门，在原地址退避重连。其他 HTTP 拒绝和重定向停止重连。恢复身份验证和账户同步前不放行新委托。详见 [握手中断处理](Protocol.md#interrupted-upgrades)。
