# 中泰证券 XTP 标准版自检

**目前只能检查 SDK，不能登录、同步或下单。** 自检无需配对码、测试账号或密码，不启动网关，不加载动态库，不连接中泰服务器。已有富途网关可以继续运行。

## 检查方法

使用[中泰官方 Python SDK v2.2.50.8](https://github.com/ztsec/xtp_api_python/releases/tag/v2.2.50.8)。将 `XTP_SDK_DIR` 指向解压后的项目根目录或其中的 `bin/Linux/centos7+python3.9`。不要将它指向 XTP-Pro、行情库或网关状态目录。

```bash
XTP_SDK_DIR="/本机路径/xtp_api_python-2.2.50.8" .venv/bin/broker-gateway channels --broker xtp
```

| 字段 | 含义 |
|---|---|
| `sdk_ok` | 两个交易库文件与本次核对的官方版本一致。没有指定目录时为 `false`。 |
| `libraries` | `verified` 表示长度和 SHA-256 都匹配。其他版本、自行编译的包、缺失或不可读的文件都无法通过该项。 |
| `platform_ok`、`python_ok` | 本机系统架构、解释器分别是否符合该 Linux 预编译包的要求。未验证运行时动态链接。 |
| `test_identity_verified`、`ready` | 本版均为 `false`。SDK 校验通过也无法证明连接的是测试账户。 |

## 为什么还不能同步

[中泰常见问题第 4 节](https://xtp.zts.com.cn/docs/xtp-api/常见问题/API常见问题.html)说明，用户在[中泰官网](https://xtp.zts.com.cn/)申请现货测试账号后，申请页面才显示对应交易地址。公开的 [Login 接口](https://github.com/ztsec/xtp_api_python/blob/v2.2.50.8/XTP_API_20250806_2.2.50.8/bin/include/xtp_trader_api.h)要求传入地址和端口。[账户类型枚举](https://github.com/ztsec/xtp_api_python/blob/v2.2.50.8/XTP_API_20250806_2.2.50.8/bin/include/xtp_api_data_type.h#L329-L337)仅区分普通、信用、衍生品与未知类型。需要先从可信来源确认测试专用地址及适用账号，再开发本地只读连接。仅凭用户填写的地址或普通账户标志无法校验仿真身份。

若日后用于多日策略对比，应先在测试控制台核对撮合和资金设置。默认轮询会交替产生未成交、全成、部分成交和废单等结果。支持的沪深普通股票可选 `quote` 盘口撮合，API 发单时部分 `order_client_id` 数值还会覆盖控制台设置。测试环境默认每日重置资金和持仓，跨日运行需要设置保留。收盘后的行情可能是回放。详见上述常见问题第 4.2 节。

## 复核记录

2026-12-17 从官方发布包与同一版本仓库分别获取 `libxtptraderapi.so` 和 `vnxtptrader.so`，两个来源逐文件 SHA-256 一致。版本提交为 `78cc395313cfc8835feef89342b611f89731e9ef`。用下列命令与 [xtp.py](../src/broker_gateway/adapters/xtp.py) 的指纹复核。新版本需重新检查架构、依赖与身份字段。

```bash
cd "$XTP_SDK_DIR/bin/Linux/centos7+python3.9"
shasum -a 256 libxtptraderapi.so vnxtptrader.so
file libxtptraderapi.so vnxtptrader.so
```

这两个文件均为 Linux x86_64 ELF。扩展导出 `PyInit_vnxtptrader`，依赖 Boost.Python 3.9 及 Boost 1.80 的 thread、date_time、system 和 chrono。主网关需要 Python 3.10 以上。后续可用隔离的 Linux 进程运行该包，或按官方说明重新编译兼容版本。macOS 附带的 C++ 交易库为 x86_64。本次 Apple Silicon / CPython 3.12 实测文件匹配，系统与解释器检查未通过。没有运行 SDK、登录或发送委托。

另用 `clang++ -std=c++17 -fsyntax-only` 对同包的 `xtp_trader_api.h` 检查了 `OnQueryAsset`、`OnQueryPosition`、`OnQueryOrder` 三项回调签名及对应可用资金、预扣资金、持仓、可卖量、委托号、成交量与状态字段。编译期检查通过，未链接或运行交易库。
