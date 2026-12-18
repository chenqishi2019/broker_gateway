# 东财掘金独立端 · 本机自检

想看部分成交后撤单，直接运行下面的合成演练。已经有东财仿真账户和 Windows 电脑，跳到[核对终端输出](#核对终端输出)。全程不需要平台配对码、交易密码或 API 密钥。

## 本机自检

在 macOS、Linux 或 Windows 上准备 Git 和 Python 3.10 以上版本。这里只用 Python 标准库。已有本渠道的专用副本时，在原目录核对版本并用 `git pull --ff-only` 更新，跳过克隆。不要在正在运行的富途等服务目录执行。

```sh
git clone https://github.com/chenqishi2019/broker_gateway.git broker-gateway-emquant
cd broker-gateway-emquant
```

macOS 或 Linux 可用以下命令。若默认 Python 版本偏低，改用已安装的 `python3.12`。

```sh
python3 -I -S -B scripts/emquant_probe.py --demo
```

Windows 在 PowerShell 运行以下命令。示例使用官方 Python 3.12 和 Python 启动器。

```powershell
py -3.12 -I -S -B .\scripts\emquant_probe.py --demo
```

在本机用助手安装时，可以复制这段话。

> 请在独立目录按公开仓库 https://github.com/chenqishi2019/broker_gateway 的 docs/Emquant.md 运行东财掘金 --demo。本次仅使用合成数据，不读我的账户或目录，不安装终端，不用配对，不启动网关或策略。告诉我演练是否通过、部分成交和确认撤单后可用资金及持仓的变化。

**怎样看结果**　`source=synthetic` 和 `local_checks_ok=true` 表示演练通过。脚本在内存核对沪深买卖和撤单字段，再用两组预设回报对账。示例以 10 元限价买入 200 股，按 9.90 元成交 100 股，忽略费用。

| 回报 | 已成交 | 可用资金 | 委托冻结 | 持仓 / 当日可卖 |
|---|---:|---:|---:|---:|
| 部分成交 | 100 股 | 8,010 元 | 1,000 元 | 100 / 0 股 |
| 剩余 100 股已撤 | 100 股 | 9,010 元 | 0 元 | 100 / 0 股 |

撤单申请不会生成第二笔成交。只有后续回报确认已撤，且资金表更新，才会看到未成交部分的冻结资金释放。两组数据均为测试样例，脚本不推算或改写本人的余额。

## 核对终端输出

这一步需要本人在 Windows 上使用东财掘金独立端。没有终端时，做到上面的合成演练即可。

1. 本人进入[掘金测试申请](https://emt.eastmoneysec.com/apply/jj-test-apply)，选择适用的用户类型，等待审批并核对有效期。在[官方下载页](https://emt.eastmoneysec.com/down)选择 **东财掘金独立端**。请勿使用 EMT 极速交易 API 或掘金线上仿真的账号代替。首次使用本工具时按上面步骤克隆独立副本。
2. 如需校验安装包，先执行下方第一条命令并选择安装文件。工具只读文件，按已核对的 Emgm3-x64-3.24.2.1 大小及 SHA-256 比对。[版本记录](EMT.md#2026-12-17-复核记录)以外的版本须重新核验，不能据此判断新版是否可信。工具不会运行安装程序。
3. 本人安装并登录后，打开 **账户管理 → 仿真账户**，选择或创建专用仿真账户，按需设置虚拟资金。确认终端显示的是仿真。打开 **交易工具 → 文件单**，仅开启该仿真账户的 **输出**，选择 CSV 和本机独立目录。保留资金、持仓、日内委托、委托执行回报四项。不要开启文件单输入，输入服务会扫描已有文件。不要使用网络盘、WSL、同步盘或复用其他账户的目录。
4. 运行下方第二条命令，选择输出目录中**以该仿真账户 ID 命名的子目录**。脚本只读取四个固定文件，不扫描其他账户。没有图形选择器时，在本机按隐藏提示输入绝对路径。请勿把文件、路径、账号、明细截图或登录信息发给助手。
5. 默认只看数量、委托状态统计与文件修改时间范围。如需逐项核对，在本机交互终端运行第三条命令，重新选择账户子目录。该模式会显示金额、证券代码和数量，仅供本人查看。

```powershell
py -3.12 -I -S -B .\scripts\emquant_probe.py --installer
py -3.12 -I -S -B .\scripts\emquant_probe.py
py -3.12 -I -S -B .\scripts\emquant_probe.py --details
```

| 输出文件 | 核对内容 |
|---|---|
| `cash.csv` | 可用资金、余额、委托冻结、净值。使用 `order_frozen(ord_frozen)`，不把持仓占用资金 `frozen` 当作可用或重复扣减。 |
| `position.csv` | 总持仓、今日持仓、当前可卖 `available_now(avl_now)`、均价和市值。 |
| `order_status.csv` | 日内委托及待报、已报、部成、已成、已撤、拒绝、过期状态，保留撤单之前的累计成交。 |
| `execution_report.csv` | 回报类型 15 计入成交，19 单列撤单拒绝。核对原委托、累计数量、金额与均价，冲突或遗漏即失败。 |

**何时需要重查**　四表都要有表头，资金必须为一行。空仓、无单、无成交可各自只有表头。工具要求 UTF-8（可含 BOM）、官方 CSV 列名、单表最大 8 MiB，仅处理普通沪深股票多头及限价单。连续读取两次，变化或数据不一致时最多尝试三轮。持续失败时核对下行是否中断、是否选错了目录或导出格式。下行中断可能遗漏流水，不能补造空表、推算成交或重发订单。

`source=local_exports` 仅说明读到选定目录的导出数据。即使文件一致，仍可能是旧快照。文件中没有可信的仿真身份、实时会话状态或共同快照版本。工具不会写入文件单、联网、上传数据或注册执行渠道。`account_checked`、`simulation_verified`、`connected` 和 `execution_enabled` 均保持 `false`。退出码 0 表示本次本地检查通过，1 表示失败或取消，2 表示用法不符。

## 验证范围

依据[东财快速开始](https://emt.18.cn/api/quant-help/guide/guide.html)、[文件单使用指南](https://emquant.18.cn/file-help/doc/file_order/scanner_v2.html)和[官方 CSV 规范](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html)。当前在 Mac 核对了字段、合成回报和错误处理，未用 Windows 终端联调。委托预览仅核对字段，未做真实订单的额度校验和跨日防重。后续需在 Windows 验证真实导出格式、仿真身份和会话新鲜度，再评估配对和只读同步。当前不能用这个渠道运行策略。
