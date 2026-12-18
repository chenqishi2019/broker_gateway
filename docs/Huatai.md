# 华泰证券沪深模拟交易接入核对

**已有内地华泰证券账户，优先向服务经理申请华泰 QMT 模拟版的独立沪深股票模拟账户。** 华泰公开提供模拟客户端。普通证券账户能否直接登录、个人准入条件、资金门槛、外部程序权限和隔日清算规则，公开资料未能确认。当前网关尚不能同步华泰账户或提交委托。

已有官方模拟版和极简模式的，可先运行 [Windows 本机检查](QMT.md)，用 `huatai` 核对 SDK 和权限标记。无需登录网关。

## 一次问清

可通过开户营业部、服务经理或[华泰证券官网](https://www.htsc.com/site-services/downloads)列出的 95597 咨询。

> 我是已有华泰证券账户的个人客户，想申请华泰 QMT 沪深股票模拟版。个人能否开通，需要多少资产、哪些手续或费用？模拟账户有独立登录和明确的仿真标识吗？隔日资金、持仓和可卖数量是否连续？模拟客户端能否以极简模式登录，允许本人电脑上的外部 Python 程序通过 XtQuant 查询资金、持仓、委托和成交吗？模拟报单和撤单是否另需授权？是否允许程序接收来自本人策略平台的指令？

只需核对开通条件、接口文档和终端支持情况。不要向平台或聊天发送账号、密码、验证码或令牌。

## 选哪个入口

| 官方入口 | 已核实的能力与限制 |
|---|---|
| [华泰 QMT](https://inst.htsc.com/helpOnline?productId=60&moduleCode=1) | 下载页分别列出模拟版和实盘版。客户端要求 x86 架构的 64 位 Windows，推荐 Windows 10。macOS 和 Linux 不受支持。 |
| [迅投 XtQuant](https://dict.thinktrader.net/nativeApi/start_now.html) | 外部 Python 程序需连接已经登录的 MiniQMT 客户端。[迅投常见问题](https://dict.thinktrader.net/nativeApi/question_function.html)说明极简模式和函数下单权限。华泰模拟版是否开放这些功能需由华泰确认。 |
| [华泰 MATIC 测试版](https://inst.htsc.com/helpOnline?productId=4&moduleCode=1&pageId=2330) | 服务经理单独开通测试号，限交易日 9:30 后登录。使用仿真行情和模拟撮合，无模拟清算，隔日资金、持仓可能中断，部分 MQuant 接口不可用。适合接口测试，难以评估跨日策略。 |
| [MQuant 使用限制](https://inst.htsc.com/helpOnline?productId=4&moduleCode=1) | 进入“常见问答 → MQuant → 数据交互”。该模块运行在本地 MATIC 客户端内，默认禁止外网访问、跨进程通信，读文件也受限。接收平台 WSS 指令需要华泰另行明确允许的接入方式。 |
| [华泰 Mac 客户端](https://www.htsc.com/site-services/downloads) | 提供看盘和交易。公开手册中未找到可由外部程序调用的沪深股票模拟交易接口，也未核实有个人可直接从服务器调用的交易 API。 |
| [华泰国际涨乐全球通](https://zlglobal.htsc.com.hk/zl/zh-hans/help/) | 属于另一套账号和权限体系。未找到个人可调用的沪深股票模拟交易 API。[北向交易说明](https://zlglobal.htsc.com.hk/zl/zh-hans/help/northbound-connect-trading-stock-for-mainland-china.html)另列内地投资者限制。 |

当前网关支持 macOS 和 Linux。即使取得 QMT 模拟号，也需先解决 Windows 本机接入和凭证保护，并验证能可靠区分仿真与真实账户。验收应先查询资金、持仓、委托与成交，核对隔日数据。下单和撤单另行授权。

## 2026-12-17 公开文件核验

- 华泰 QMT 模拟客户端 V2.1.31.3 的官方链接返回 HTTP 200，分段请求返回 206，前两字节为 Windows 可执行文件标记 `MZ`。
- 从[迅投下载页](https://dict.thinktrader.net/nativeApi/download_xtquant.html)取得 `xtquant_250807.rar`，静态检查了 `xttrader.py` 的账户查询、持仓、订单、成交、报单与撤单方法。
- 读取 MATIC 测试包 7.29.0 的 ZIP 目录及 `mquant_api.py`，校验长度和 CRC 后静态核对查询和委托接口。未安装终端、加载 SDK、登录或发单。以上结果仅能证明公开文件和接口定义可获取。
