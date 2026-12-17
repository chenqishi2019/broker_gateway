# 同花顺 SuperMind 的沪深股票仿真接入核验

**控制端建议显示「待确认独立仿真接入」**。Mac 有本地 Python SDK。现有公开说明无法确认，外部网关能否脱离同花顺终端，单独指定一个沪深仿真账户查询资金、持仓、委托和成交。当前不开放账户选择、策略绑定或下单，用户无需提供凭证。

## 三种使用路径

| 路径 | 已核实的行为 | 对网关的意义 |
| --- | --- | --- |
| [网页模拟交易](https://quant.10jqka.com.cn/view/help/10) | 在 SuperMind 平台内运行策略，可配置 Webhook 接收通知 | 公开说明中的通知方向是从 SuperMind 推出，未发现可供外部策略提交意图或对账的独立账户接口。 |
| [仿真柜台](https://quant.10jqka.com.cn/view/help/10) | 先在客户端登录目标资金账户，再在研究环境中创建指定账户的 `TradeAPI`。[交易接口示例](https://mindgo.10jqka.com.cn/research/users/376557922/f4989e80430f214ae22707e64e44a314.html)说明体验客户端使用 Windows，展示了资金、仓位和委托查询。 | [官方 FAQ](https://quant.10jqka.com.cn/view/help/16)说明免费仿真体验版仅支持模拟账户。当前网关支持 macOS 和 Linux。直接部署 Windows 客户端流程还需要解决系统兼容和独立进程访问问题。 |
| [本地 Python SDK](https://pypi.org/project/supermind/0.3.1/#files) | 包含 Mac ARM64 和 Intel 版本。[官方 FAQ](https://quant.10jqka.com.cn/view/help/16)另列付费本地 SDK。 | 有可用的程序包与交易类。需向厂商核实股票仿真权限、终端依赖及如何校验账户环境，不能根据能导入类判定已连通。 |

## 公共包验证

在独立临时目录下载 `supermind==0.3.1` 的 CPython 3.12、macOS ARM64 和 Windows x86-64 两个 wheel，分别按 [PyPI 元数据](https://pypi.org/pypi/supermind/0.3.1/json) 核对 SHA-256。两包均包含 `supermind.mod.tradeapi`，未包含终端示例中的独立 `tick_trade_api` 包。Mac 包在 `supermind.api` 导出 `TradeAPI`。两个入口的授权方式是否一致仍待厂商核实。

在 Apple Silicon 机器的临时 CPython 3.12.15 虚拟环境中安装成功。仅允许预编译包时，依赖 `PyYAML 5.3.1` 没有可用 wheel。允许在独立环境从源码构建这个依赖后，安装完成。

将 HOME 设为临时空目录并通过 macOS 沙盒禁用网络，执行 `from supermind.api import TradeAPI` 成功。首次读取导出对象的模块信息时，SDK 触发延迟加载并返回 `APIException 账号未登录, 请先登录!`。测试止于此处，未登录、未创建交易对象、未调用账户方法。仅测试 import 会误报成功。该错误不能判断股票仿真服务是否开放。

## 进入账户测试前

向官方支持核实本地 SDK 在 macOS 或 Linux 的独立 Python 进程中能否指定**免费股票仿真**资金账号，只读访问是否收费，是否需要保持同花顺终端登录，以及能否核实账户类型、交易品种和模拟环境。需要明确资金冻结、可卖数量、累计成交、历史委托、错误码和断线重连的返回语义。

若确认存在独立只读接口，下一步由账户所有人在本地授权专用仿真账号，逐项对照客户端，验证断开后不会回退到其他账号。仅有 Windows 客户端方案时，需单独评估 Windows 凭证隔离与终端桥接。不要用实盘账号、未公开接口或自动操作客户端界面来补足缺少的鉴权信息。
