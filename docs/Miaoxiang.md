# 东方财富妙想模拟组合检查

**只支持本机文件检查。** 本渠道未开放账户同步和委托。它是东方财富网的独立模拟组合服务，与东方财富证券 EMT 分开。网关不需要妙想密钥，不会执行第三方脚本。

## 本机检查

在网关仓库运行 `.venv/bin/broker-gateway channels --broker miaoxiang` 即可看到当前限制。无需初始化、配对或登录。已取得下方指定版本公开 ZIP 时，可选做离线比对。

```bash
MIAOXIANG_SKILL_ZIP="$HOME/Downloads/eastmoney-stock-simulator-1.0.4.zip" \
  .venv/bin/broker-gateway channels --broker miaoxiang
```

- `package_status=matched` 和 `sdk_ok=true` 仅表示 ZIP 字节一致。网关不解压、不导入、不检查本机密钥。重新打包的同版本文件也可能不匹配。
- `security_ok=false` 记录检查时的版本安全结论。`ready=false` 表示网关不会同步或下单。两者都不会因包匹配而改变。

## 公开材料与复核

2026-12-17 从[妙想技能目录](https://marketing.dfcfs.com/views/finskillshub/index)及[公开列表](https://mkapi2.dfcfs.com/finskillshub/skill/list)核对 `mnzh` 条目。该条目指向 [ClawHub 发布页](https://clawhub.ai/qqk000/skills/eastmoney-stock-simulator)。仅静态比对 1.0.4 的[版本文件清单](https://clawhub.ai/api/v1/skills/eastmoney-stock-simulator/versions/1.0.4)和[下载包](https://clawhub.ai/api/v1/download?slug=eastmoney-stock-simulator&version=1.0.4)。文件摘要一致，官方压缩包在本次两次下载中均为 11,689 字节，SHA-256 为 `d969d93286a80c4eacd2dae22f03e780e9780b3d7900fbba671ec0ac1125dca5`。

此次复核有三项阻碍。

1. [特定版本核验](https://clawhub.ai/api/v1/skills/eastmoney-stock-simulator/verify?version=1.0.4) 返回 `decision=fail`、`security.status_not_clean`。静态查看发现脚本会向可配置地址发送密钥，并包含模拟交易操作。不要为网关安装、运行此脚本或向其提供密钥。
2. 公开脚本对资金、持仓和委托的请求都未指定目标组合，依赖网页绑定。持仓返回说明未列出 `accID`，资金或委托示例也未稳定提供非空账号。网页切换绑定时，无法逐项验证数据仍属于本机选定的组合。接入前需要能锁定目标身份并逐项核验的接口。
3. 技能目录标明普通版每日 1,000 次、专业版每日 3,000 次。按网关现有 30 秒间隔、每轮最少三次查询估算，连续一天约需 8,640 次，尚未计入重复核对与重试。后续应核实实际计费方式、额度刷新规则，独立设计低频查询和超限暂停。

本次没有向妙想账户接口发请求，真实登录、持仓、订单、额度扣减均未经账户验证。
