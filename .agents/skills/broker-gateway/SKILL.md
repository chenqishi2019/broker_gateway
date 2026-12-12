---
name: broker-gateway
description: Install, pair and diagnose the user-owned Quant Broker Gateway without exposing credentials.
---

先完整读取仓库 README.md 和 docs/Protocol.md。操作用户自己的网关，不管理平台服务。

1. 核对 Linux/macOS、Python 3.10+、Git、用户目录和私有仓库访问权限。Windows 当前不支持，不能引导登录、写入凭证或绕过平台检查；不要猜测 ACL 配置。使用用户自己的 GitHub 身份，不复制管理员 GitHub 配置、SSH key 或凭证。
2. 从固定、可审阅的发布版本安装到独立目录和虚拟环境；运行 scripts/install.sh。不将环境秘密打印到对话。
3. `init` 填平台展示的地址；公网必须 WSS，证书校验不可关闭。`pair` 的临时码由用户在隐藏终端输入，不作为命令参数或对话文本。
4. `login-futu` 打开官方授权页，由用户手动登录。不要用工具读取 config/credentials/futu-oauth 文件内容，不索取密码、令牌或验证码。
5. `accounts` / `select-account` 为本地账户枚举和用户明确选定的只读同步。选择账户会向平台上传资金/持仓/订单，先说明这一点。
6. 只有用户明确指定账户、run_id、标的与额度后才能执行 authorize；默认模拟。当前不实现真实交易，不把 Mock 当券商。
7. 运行 status/doctor 诊断。doctor 不下测试单。常驻进程使用系统服务，不让 LLM 逐单决策或反复重启重复下单。
8. 遇到 UNKNOWN 停新单并核对，不能删除 ledger.db 或换请求编号绕过去重。pause 不等于撤单成功。
9. 升级只在目标仓库 git pull --ff-only；不覆盖用户状态，不向新地址自动传递旧设备凭证。
