# 东方财富证券 EMT 与东财掘金自检

**两项目前均限离线检查。** EMT 使用柜台 SDK。东财掘金依赖 Windows 桌面终端。`channels` 只核对指定的下载包，不解压、不运行、不登录。东财掘金独立的[合成演练与终端导出核对](Emquant.md)由本人另行运行。

## EMT 极速交易 API

从东方财富证券[下载页](https://emt.eastmoneysec.com/down)选择 EMT 极速交易 API 的 SDK 下载，或进入[更多语言](https://emt.eastmoneysec.com/down/other-language/1)选择 Python。保留原始 ZIP 文件名，将 `EMT_SDK_DIR` 指向下载目录。任一包均可单独核对。

```bash
EMT_SDK_DIR="/本机下载目录" .venv/bin/broker-gateway channels --broker emt
```

`packages` 分别列出每个 ZIP 的校验结果。至少一份与当前记录的原包一致时，`sdk_ok=true`。只使用标为 `verified` 的文件。其他版本也可能显示 `mismatch`。Linux x86_64 的平台检查与 SDK 校验各自独立，不验证 Python ABI 或动态链接。

进入只读联调前须先取得官方仿真测试申请结果，并找到可独立核验的测试地址与账户身份。[EMT FAQ 第 16 问](https://emt.18.cn/api/help/md_input_2EMTAPI__FAQ.html)说明仿真交易使用 TCP，实盘同样支持 TCP。[账户类型](https://emt.18.cn/api/help/emt__api__data__type_8h_source.html)只区分普通、信用、衍生品和未知类型。TCP 连接成功和普通账户类型都不足以确认仿真。当前 `test_identity_verified` 和 `ready` 始终为 `false`。不要向网关提供账号、密码或交易地址。

## 东财掘金独立端

在同一[下载页](https://emt.eastmoneysec.com/down)找到东财掘金独立端。已经下载 Windows 安装包时，可指定该文件核对完整性。无需为自检安装终端。

```bash
EMQUANT_INSTALLER="/本机下载目录/Emgm3-x64-3.24.2.1.exe" .venv/bin/broker-gateway channels --broker emquant
```

`installer_status=verified` 仅代表原始下载包与记录一致。按[官方快速开始](https://emt.18.cn/api/quant-help/guide/guide.html)，需要在 Windows 终端内选择仿真交易，账户管理中可以创建仿真账户并设置费用和资金。终端也支持实盘。独立工具可核对四份 CSV，文件无法证明仿真身份。此渠道不能代用其他掘金服务的登录。

## 2026-12-17 复核记录

在隔离临时目录下载下列公开文件并对照官网下载页的 MD5，以原包 SHA-256 作为[本地校验值](../src/broker_gateway/adapters/emt.py)。如需重新核对可执行 `shasum -a 256 文件名`。更新版本需同时复核 SDK 的接口和仿真身份识别方式。

| 文件 | 官网 MD5 | 检查结果 |
|---|---|---|
| EMT_API_Python_V2.27.0.zip | `ec40d2189aede70c315b0ed38cd61cb3` | Linux 的 vnemttrader.so、libemt_api.so 为 x86_64 ELF。静态解析 tradertest.py 核对查询和回调签名。 |
| EMT_API_CPP_V2.27.0.zip | `24371781c4b2bc2d54567f260f7bcb91` | 用 clang++ 的 `-fsyntax-only` 对官方头文件检查资金、持仓、委托回调和字段。 |
| Emgm3-x64-3.24.2.1.exe | `50e1b8422ead049f9ef2abf6c75f1c7c` | 确认为 Windows PE 安装包，未安装。 |

[交易查询接口](https://emt.18.cn/api/help/emt__trader__api_8h_source.html)和[回报结构](https://emt.18.cn/api/help/eoms__api__struct_8h_source.html)的核对结果如下。后续必须按会话和请求编号归集查询，等完整回报到达后再生成快照。

| Python 查询 | 回调 | 核对过的回报字段 |
|---|---|---|
| `queryAsset` | `onQueryAsset` | `buying_power`、`withholding_amount`、`account_type` |
| `queryPosition` | `onQueryPosition` | `total_qty`、`sellable_qty` |
| `queryOrders` | `onQueryOrder` | `order_emt_id`、`qty_traded`、`qty_left`、`order_status` |

本次 Apple Silicon 主机未运行 SDK，未验证账户、实时数据、委托或撤单。
