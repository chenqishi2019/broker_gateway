# 中银系机构的沪深股票仿真账户接入核验

2026 年 12 月 17 日核验。当前三项都不能作为经过验收的网关账户。优先向中银证券核实是否向个人提供带 MiniQMT 外部接口的独立股票仿真账号。未取得官方确认前，不向用户索取账户或交易密码。

| 机构 | 官方公开的产品 | 控制端建议 |
| --- | --- | --- |
| 中银证券（中银国际证券股份有限公司，内地） | Windows 迅投 QMT 和独立的沪深 A 股模拟炒股练习赛。 | Windows 终端可下载，仿真接口权限待确认 |
| 中银国际证券有限公司（香港） | 手机和网上交易，提供沪深股通北向证券服务。 | 未确认个人仿真 API |
| 中国银行（香港）有限公司 | 网页和手机模拟证券投资平台，支持 A 股。 | 有模拟平台，未确认外部接口 |

## 中银证券（内地）

若已确认中银提供独立仿真柜台和极简模式，可用 `boci` 运行 [Windows 本机检查](QMT.md)。不要将网页练习赛或普通交易账号作为仿真身份凭证。

[官方下载页](https://www.bocichina.com/main/software/index.shtml)列出的中银证券迅投 QMT 客户端为 Windows 版 2.1.26.0，更新于 2026 年 10 月 14 日。说明提到适用较大资金量、高换手率等策略客户，没有给出个人申请的最低金额、开通流程或保证包含 MiniQMT。该页的机构 PB 终端、专业投资者 ATX、股票期权仿真客户端都不能据此认定为个人股票仿真 API。

[模拟炒股练习赛规则](https://mncg.bocichina.com/match/matchdetail/intro/292)列明每个账户初始 100 万元，交易沪深 A 股，买入委托冻结资金，卖出委托减少可卖数量。规则页面不能证明现在可报名，也没有说明账户可以登录 MiniQMT。保留网页体验入口和自动化账户接入两种独立状态。

### 迅投 SDK 离线验证

从[迅投官方版本页](https://dict.thinktrader.net/nativeApi/download_xtquant.html)下载 `xtquant_250807.rar`，仅查看压缩包目录、`xtquant/doc/xttrader.md`、`xtquant/xttrader.py` 和 `xtquant/xttype.py`。未安装中银终端，未加载交易库、登录或下单。此次文件的 SHA-256 为 `905f645c4c0db2b6f2c598f70c03c2c02eb282c5ceb11b550e63da702e613c2b`。

- [XtTrader 接口](https://dict.thinktrader.net/nativeApi/xttrader.html)通过本机 MiniQMT 工作。包内说明要求先启动 MiniQMT，指定客户端的 `userdata_mini` 目录和独立会话 ID。该路径依赖终端，未核实中银证券是否提供独立远端交易地址。
- 包内 `xtpythonclient` 只有 Windows x64 原生扩展，覆盖 CPython 3.6 至 3.13。当前 macOS 和 Linux 网关无法直接加载。未来需评估 Windows 端账户凭证的本地隔离、进程权限和独立桥接。
- 源码存在 `query_account_infos`、`query_stock_asset`、`query_stock_positions`、`query_stock_orders` 和 `query_stock_trades`。其中 `account_type` 表示股票、信用等业务品种。包内 `XtAccountInfo` 文档未给出 `account_classification` 对应模拟或真实的可验证枚举，不能单凭 `STOCK` 认定为模拟账户。

**申请前向中银证券核实**个人客户能否申领独立沪深股票模拟资金账号，哪一版终端提供 MiniQMT 和外部 Python 权限，是否有资产、活跃度、费用或其他申请条件。还需确认能否只读查询、模拟环境的可校验标记及历史委托查询范围。[官方客服](https://www.bocichina.com/main/software/index.shtml)列出的服务热线为 956026。

## 中银国际证券（香港）

[官方交易渠道](https://www.bocionline.com/tc/securities/channels_sec/index.shtml)列有手机、网上交易及电话服务，[软件下载](https://www.bocionline.com/tc/cust_service/download_software/index.shtml)提供安卓和 iPhone 入口。[交易市场说明](https://www.bocionline.com/tc/securities/market/index.shtml)有沪深股通北向交易，覆盖指定股票。零售产品页面未找到可核验的个人程序化交易申请、直连 SDK 或沪深模拟资金账户接口，不能据此判断所有机构渠道均不存在。

可向[中银国际证券客户服务中心](https://www.bocionline.com/tc/cust_service/contact/index.shtml)核实个人客户是否可申请独立仿真密钥、北向模拟交易品种、只读权限、是否依赖特定终端与官方开发文档。此次未联系券商。

## 中银香港（银行）

[银行的模拟证券投资平台](https://www.bochk.com/tc/investment/securities/virtual.html)提供港币与人民币虚拟资金各 100 万元，网页和手机均可体验，涵盖港股与中国 A 股。该页面未说明外部账户查询或下单 API，亦不能用于证明香港中银国际证券或内地中银证券的仿真接口权限。
