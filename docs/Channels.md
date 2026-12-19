# 选择模拟账户渠道

在安装好的网关目录运行以下任一命令。自检检查本机环境或指定的公开安装包，不登录、不读账户文件、不下单。即使本机检查通过，也不表示账户已经开通。

```bash
.venv/bin/broker-gateway channels
.venv/bin/broker-gateway channels --broker tiger_paper
.venv/bin/broker-gateway channels --broker gmtrade
.venv/bin/broker-gateway channels --broker emquant
```

| 渠道 | 当前能做什么 | 还需要确认 |
|---|---|---|
| [富途](../README.md) · futu | 沪深模拟账户查询、策略委托、撤单、对账 | 本机登录与运行授权分别检查 |
| [老虎](Tiger.md) · tiger | 只读试用，已在 Mac 以官方 SDK 和测试回包校验 | 本人的 OpenAPI 权限、PAPER 账户、人民币资产及活动委托 |
| [老虎模拟交易](Tiger.md#模拟策略专用网关) · tiger_paper | 独立授权、订单预览、沪深限价委托、撤单和历史对账，已用真实 SDK 和模拟回包验证 | 需本人唯一 PAPER 授权和账户联网验收 |
| [掘金线上仿真](Gmtrade.md) · gmtrade | 只读同步、原生库离线检查、本机当日委托和逐笔成交 | Linux x86_64、CPython 3.10、专用股票仿真账户及原生 SDK 服务 |
| [华泰](Huatai.md) · huatai | [Windows 模拟终端和 SDK 文件检查](QMT.md) | 模拟号、极简模式和外部 API 权限 |
| [中银证券](BOC.md) · boci | [Windows 终端和 SDK 文件检查](QMT.md) | 独立模拟账户以及程序查询和委托权限 |
| [中泰 XTP](XTP.md) · xtp | 核验本地官方 SDK 文件和系统 | 独立兼容环境、获批现货测试地址、账户身份 |
| [东财掘金独立端](Emquant.md) · emquant | 跨平台合成演练、安装包与本机导出文件只读核对 | Windows 仿真终端实测、可信环境和同步时效检查 |
| [东方财富证券 EMT](EMT.md) · emt | 核验本地 SDK | EMT 测试账号与地址 |
| [东方财富妙想](Miaoxiang.md) · miaoxiang | 静态核对技能包，不运行第三方脚本 | 组合身份、访问安全和查询限额 |
| [同花顺](SuperMind.md) · supermind | 检查包版本，已在 Mac 验证 SDK 可导入 | 脱离客户端的仿真权限 |
| [长桥](https://open.longbridge.com/zh-CN/docs/qa/general) · longbridge | 查询市场范围 | 官方未列出沪深 A 股模拟委托支持 |

本地软件测试渠道 `mock` 不连接券商。外部账户中，富途和独立的老虎模拟交易网关实现了策略执行。原老虎和掘金渠道保持只读。所有渠道都不支持真实资金交易。

## 老虎与掘金只读试用

1. 每个渠道使用单独安装目录、虚拟环境、状态目录与新配对，一个渠道一个设备。不要更新正在交易的服务。先按 [README](../README.md) 下载、安装，跳过富途初始化与登录。以下以老虎为例，掘金需在受支持的系统上把 `channel` 设置为 `gmtrade`。

```bash
channel=tiger
state="$HOME/.local/share/broker-gateway-$channel"
.venv/bin/python -m pip install -e ".[$channel]" &&
.venv/bin/broker-gateway channels --broker "$channel"
```

2. 检查 `blockers`，按相应文档补齐依赖。首次接入才执行初始化，从平台复制不含凭证的 WSS 地址。已有安装沿用原地址与状态目录。

```bash
.venv/bin/broker-gateway --state-dir "$state" init --broker "$channel" --name "$channel-readonly" --url '替换为平台显示的 WSS 地址' &&
.venv/bin/broker-gateway --state-dir "$state" doctor
```

3. 先看 `transport=handshake_ok`。未配置账户时 `broker_auth=unavailable` 符合预期。本人按 [Tiger](Tiger.md) 或 [Gmtrade](Gmtrade.md) 准备本机凭证，不再重复初始化。在本人终端执行以下命令，仅本人核对完整账户。

```bash
.venv/bin/broker-gateway --state-dir "$state" accounts
```

4. 确认账户类型、市场与归属后，在“券商账户 → 添加券商账户”选择对应渠道，为新设备生成临时码。在本人终端按提示完成配对，核对平台账号。已配对时跳过。

```bash
.venv/bin/broker-gateway --state-dir "$state" pair
```

5. 选择账户会向平台同步账户标识、资金、持仓和委托。确认同意后，仅在本人终端输入上一步查询到的账户代号。不要分享完整输出。

```bash
bash -c 'read -r -s -p "account_ref: " ref && [ -n "$ref" ] && .venv/bin/broker-gateway --state-dir "$1" select-account --account "$ref"' _ "$state" &&
.venv/bin/broker-gateway --state-dir "$state" status
```

6. 首次只读同步时，确认配对成功、账户正确、所有账户 `execution_enabled=false` 且 `allowed_run_id` 为空，没有重复服务，再启动一次。助手已经启动时请直接核对结果。回到平台核对同步时间并与官方资金、持仓和挂单逐项对照。连接异常时保留账本和原配对。切勿用授权交易或下测试单排查。

```bash
.venv/bin/broker-gateway --state-dir "$state" run
```
