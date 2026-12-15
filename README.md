# Broker Gateway · 富途模拟账户接入

用自己的电脑连接富途沪深模拟账户。策略在平台运行，券商凭证留在本机。首次接入只同步你选定的账户。**只需要查看资金和持仓时，完成下面三步即可。** 当前不支持真实资金交易。

## 让本地助手安装

打开 [券商账户](https://121.41.55.206/gateways)，点 **添加券商账户 → 复制安装说明给 Codex / 其他本地助手**，粘贴给能操作这台电脑的助手。无需 GitHub 账号。助手会检查已有安装、准备 Python 环境、配置连接并测试网络。等助手报告连接正常后，再生成临时码。

你只需要在本机完成三件事。

1. **配对设备。** 在自己的终端隐藏提示中输入平台临时码，核对显示的平台账号归属。
2. **授权查询。** 在富途官方页面核对账户范围和查询权限。首次连接需要单独确认。授权后，在本机查看可用的模拟账户。
3. **选择同步账户。** 在本机核对账户，确认允许平台接收该账户的资金、持仓和委托，再启动一次网关。回到券商账户页，看到正确的脱敏账户、可用资金和新的同步时间就完成了。

临时码、密码、验证码、授权链接、回调地址、令牌和完整账户 ID 都留在自己的电脑，不要发到聊天里。网关助手请先读 [安装及排障技能](.agents/skills/broker-gateway/SKILL.md)。

## 自己安装或核对助手的操作

支持 macOS / Linux，需 Git 和 Python 3.10 以上（含 3.10）。Windows 暂不支持。网关走富途 WebAPI，无需安装 OpenD。

**已安装过** 请从原目录运行 `.venv/bin/broker-gateway status`，使用原来的系统用户和状态目录。若已有服务正在运行，请直接在平台检查同步，不要再启动一份。首次安装才执行下列命令。每个命令块成功后再进行下一步。

```bash
git clone https://github.com/chenqishi2019/broker_gateway.git &&
cd broker_gateway &&
python3 --version
```

若默认 Python 版本足够，执行 `bash scripts/install.sh`。若默认是 3.9 或更旧，先查找本机已有的 3.10+ 解释器。例如已安装 Python 3.12 时，改用 `GATEWAY_PYTHON=python3.12 bash scripts/install.sh`。也可将 `python3.12` 换成已确认版本的解释器绝对路径，无需替换系统 Python。安装完成会显示网关命令帮助。

在“券商账户”页核对连接地址。以下示例使用当前平台地址，私有部署请替换为页面显示的 WSS 地址。连接地址中禁止附带凭证。

```bash
.venv/bin/broker-gateway init --name my-gateway --url 'wss://121.41.55.206/api/gateways/v1/connect' --broker futu &&
.venv/bin/broker-gateway doctor
```

看到 `transport` 为 `handshake_ok` 后再继续。首次未配对时 `paired` 为 `false`，未登录富途时 `broker_auth` 可为 `unavailable`。这些字段相互独立。默认状态目录在 `~/.local/share/broker-gateway`，目录权限为 0700，配置和凭证为 0600。若指定了其他目录，每条命令都要把同一个 `--state-dir` 放在子命令前，例如 `.venv/bin/broker-gateway --state-dir "$HOME/.local/share/my-gateway" status`。请将状态目录放在源码之外。

### 1. 配对设备

在 [券商账户](https://121.41.55.206/gateways) 进入“临时码配对”，准备好终端再生成临时码。当前有效期为 10 分钟，实际以页面倒计时为准。在你可以亲自输入的本机终端单独执行下面这一条。

```bash
.venv/bin/broker-gateway pair
```

输入时看不到字符是正常现象。核对返回的平台账号，归属不符就停止，不要选账户。若助手的终端无法让你亲自输入，请让它给出含实际安装路径的命令，在自己的终端执行。成功后 `status` 中 `paired` 应为 `true`。设备凭证到期或配对中断时，回到“管理连接设备”，对原设备点“续配 / 重新配对”，保留设备身份与本地账本。

### 2. 在富途授权只读访问

```bash
.venv/bin/broker-gateway login-futu
```

**授权页面找不到“模拟账户”？** 富途在授权页展示的是综合账户选项。网关在授权成功后才向富途查询模拟账户。网页没有模拟账户选项，不能据此判断你是否有模拟盘。

本次只测试模拟盘。请本人在富途官方网页核对两件事。

- **账户范围**　不要勾选真实账户或全部账户。若页面要求必须选择综合账户、默认授权全部账户，或无法确认是否涉及真实账户，请取消并停在此步。
- **权限范围**　首次只勾选 `trade:read` 查询，取消 `trade:write` 和自选列表修改 `quote:write`。查询权限也可能允许读取已授权真实账户的资产和持仓。请同时核对账户范围。

富途牛牛或 OpenD 的登录状态不能替代 WebAPI 授权。等待终端提示授权已保存，再执行 `.venv/bin/broker-gateway doctor`。`broker_auth=ok` 表示模拟账户查询成功。`selected_accounts=0` 只表示尚未选择同步账户。接下来在本机检查列表。

**怎样确认实际授权**　`doctor` 在富途模拟账户查询成功后显示 `broker_scopes`。这些值根据网关记录的授权范围生成，只在本机显示。查询成功与凭证列出的权限可能不一致。

| 字段 | 怎样看 |
|---|---|
| `trade_read`、`trade_write` | 分别对应交易查询、交易写操作。只读接入时检查 `trade_write` 为 `false`。 |
| `quote_read`、`quote_write` | 分别对应行情读取、自选列表管理。若不想允许任何写操作，也要检查 `quote_write` 为 `false`。 |
| `account_scope` | `all_authorized` 表示全部已授权账户，`specified` 表示有指定账户，`unspecified` 表示未识别到账户范围。三者都无法单独证明权限只涉及模拟账户。 |

权限显示 `null` 表示没有识别到授权范围。若发现额外的写权限或无法确认授权范围，先停下，在富途官方页面核对。不要发测试单来验证。重新登录并不保证以往凭证已撤销。

参见[富途授权范围与综合账户说明](https://open.futunn.com/zh-cn/api/qa/common)和[模拟交易账户列表](https://open.futunn.com/zh-cn/api/sim-trade/account-list)。

回调只监听本机 60355 端口。浏览器未弹出时只在本机打开终端提供的官方链接。10 分钟内未完成可重新执行该命令。在 VPS 上使用时，通过自己的 SSH 连接将电脑的 60355 转发至 VPS 的 127.0.0.1:60355，不要把回调监听到公网。富途授权与平台设备配对各自到期，按提示分别重新登录或续配。

### 3. 选定账户并保持同步

以下命令由你在自己的终端执行。`accounts` 会显示完整账户 ID，不要把输出交给助手。确认目标是沪深模拟账户（`SIMULATE`、`CN`）。首次用于策略绑定时，该账户需有可用资金、空仓，且没有未完成或状态不明的委托。

```bash
.venv/bin/broker-gateway accounts
```

**找不到沪深模拟账户时**，用相同牛牛号打开富途牛牛 App → [发现 → 模拟交易](https://support.futunn.com/topic29)。按[富途股票模拟交易规则](https://support.futunn.com/topic692)，访问即可开通包括沪深市场在内的股票虚拟账户，无需下单。授权成功后再运行一次 `accounts`。网关只列出支持的市场。若仍找不到同时满足 `environment=SIMULATE` 与 `market=CN` 的账户，停在这里，不要改用真实账户。

在目标账户的记录中找到 `account_ref`，这是网关生成的账户代号。**仅当同意平台读取该账户，且它还没有绑定时**，运行下面的命令，按提示粘贴这个代号后回车。输入时不会显示字符，无需把完整券商账号写进命令。重复选择已绑定的账户会暂停它的新委托。

```bash
bash -c 'read -r -s -p "account_ref: " ref && [ -n "$ref" ] && .venv/bin/broker-gateway select-account --account "$ref"' &&
.venv/bin/broker-gateway status
```

确认 `paired` 为 `true`，`accounts` 中有目标代号，且每个账户的 `execution_enabled` 都为 `false`。`status` 只能核对本地交易开关，富途查询权限请以本人在官方页面勾选的范围为准。仅当授权为只读且没有现有网关在运行时再执行下面的命令。

```bash
.venv/bin/broker-gateway run
```

正常运行时终端可能没有输出。本次前台运行请保持终端开启，返回“券商账户”核对新的同步时间。按 Ctrl+C 可停掉这次前台进程。日常使用请参考 [常驻服务说明](deploy/README.md)，无需让助手常开。

| 看到的情况 | 下一步 |
|---|---|
| 下载时询问 GitHub 密码 | 停止输入。核对公开仓库地址、网络和 Git 的代理设置，不需要令牌。 |
| `configuration already exists` | 回到原目录和原状态目录执行 `status`，不要重复初始化。 |
| `transport` 为 `unavailable` | 检查平台显示的 WSS 地址、网络、系统时间和证书。不要关闭 TLS 验证。 |
| 已配对，页面仍没有账户 | 确认授权有效、已选中目标模拟账户、已启动唯一的 `run`，再检查页面同步时间。 |
| `broker_auth` 为 `unavailable` | 先核对网络与本机登录状态。授权过期时重做第 2 步，保留设备绑定。 |
| 已有网关进程运行 | 用原服务查看状态，不重复启动或删除账本。 |

## 可选操作 · 让策略使用模拟账户

**到这里才涉及模拟交易权限。** 只读接入和安装测试到上一步结束。

富途[模拟下单接口](https://open.futunn.com/zh-cn/api/sim-trade/input-order)要求 `trade:write`。要使用模拟交易，先由本人在官方授权页确认可以将写权限限定在模拟账户。若只显示综合账户、账户范围不明或包含真实资金，请取消。只有确认范围后才能继续。执行 `doctor` 核对 `trade_read` 和 `trade_write` 都是 `true`。任一权限缺失或未知时，`authorize` 会保留原有本地设置并拒绝本次授权。即使权限齐全，平台也需要下方单独的本地授权才能启动。

从“启动实盘”进入“选择券商账户”后，核对账户并点击“用此账户”。返回启动窗口，确认策略和账户无误再点“确认绑定”，取得该运行的 `run_id`。随后在本机授权，按自己的意图填写允许交易的标的、单笔和每日限额、持仓上限及授权期限。本节仅适用于本人另行决定开启模拟交易的情况。若另行决定启用模拟交易，请先核实富途授权的账户范围。若写权限会覆盖真实账户或范围不清楚，停在只读阶段。不能假定富途授权页允许仅对模拟盘开通写权限。下面的额度与标的仅作说明。

```bash
.venv/bin/broker-gateway authorize \
  --account "${ACCOUNT_ID:?请先在本地设置账户ID}" --run "${RUN_ID:?请先在本地设置运行编号}" \
  --symbols SZ.000001,SH.600000 \
  --max-order 10000 --max-daily 20000 --max-position 50000 \
  --lot-size 100 --tick-size 0.01 --days 7 --enable-trading
```

本地授权完成且同步状态就绪后，返回 [“实盘”](https://121.41.55.206/live)，在对应策略的运行卡片上点击“启动运行”。需要暂停时使用同一张卡片上的“暂停运行”。

- 一账户只授权一个运行；首次只读账户代次为 1，首次绑定运行自动增至 2，同一运行暂停后重新授权保留代次。换运行必须先处理旧挂单/未知订单，且平台要支持对应迁移。
- 当前只支持普通股票限价 BUY/SELL。标的必须在明确的本地白名单；禁止融资和做空。
- `max-order` 为单笔委托金额；`max-daily` 为市场当地交易日的累计委托金额（已成交、未知结果及已取消委托仍保守计入，明确拒绝/过期不计）；`max-position` 为账户持仓价值上限。
- 首版同一账户只有一笔未终结委托时就不接下一笔新单，仍允许撤销本运行的已有订单。这减少重复预留与券商状态延迟造成的超额风险。
- 沪深默认 100 股一手；港股必须提供该标的正确交易单位/价位规则。一个本地账户策略若有不同手数的港股，需要后续逐标的规则扩展，当前不应混用不同交易单位。
- 选择账户意味着平台能看到该账户相关数据；凭证保存在用户侧不代表平台完全没有交易权。平台仍可在本地授权范围内下单。

如果已开启的本地运行在重新登录或凭证刷新后失去交易权限，网关会继续同步能读取的数据并要求重新授权。模拟下单和撤单前会再次检查当前凭证。交易权限缺失时，已有委托请在富途客户端核实。

立即停止新委托：

```bash
.venv/bin/broker-gateway pause
```

暂停会写入本地配置，运行中的进程在实际券商调用前重新检查。平台的 `pause_new_orders` 也只能收紧权限。重新开放需要本地再次 `authorize`。暂停、停止进程和断线都不等于券商已有订单已撤销。

暂停、本地下单授权到期或暂时无法同步账户时，仍可通过有效平台连接撤销本运行已知券商订单。撤单必须引用该运行已有的本地委托及确认过的券商订单 ID；账户、运行、绑定代次、连接租约与命令有效期仍会校验。券商 OAuth 自身失效时仍需在本地重新登录。

## 常驻、诊断与更新

```bash
.venv/bin/broker-gateway status
.venv/bin/broker-gateway doctor
```

`doctor` 只做连接握手、配置和账户读取，不下测试单。机器必须保持在线；休眠/关机时无法交易。一个状态目录只允许一个运行进程，不能复制同一套设备凭证并行运行。

Linux systemd 和 macOS launchd 示例在 `deploy/`；先替换示例路径和用户，再由机器所有者安装。应用账户应为无特权用户，状态目录应保存在该用户可独占访问的位置。

源码更新只在目标机器仓库中执行 `git pull --ff-only`，随后在虚拟环境中重新安装并按既有服务方式重启。升级前停新单、备份本地 `ledger.db` 和配置，重启后先对账。不要覆盖或删除账本来解决未知订单；那会失去去重和恢复依据。

## 断线与订单恢复

网关每 20 秒发应用心跳；连续 60 秒无有效确认或明确断开立即关闭发单闸门。重新连接须先核对账户再发新单；过期意图不补发。

每个 command_id 先入 SQLite 再提交券商，相同 ID 的重发返回原结果；不同内容重用 ID 拒绝。下单响应丢失标记 UNKNOWN，使用券商订单 ID 或本程序写入的精确订单备注进行核对，不能通过“价量相同”猜订单，也不能盲目重发。进程在提交中崩溃同样会恢复为 UNKNOWN。无法唯一匹配时继续停单，需账户持有人核查。

富途模拟当前使用订单累计成交数/均价轮询，不伪造独立逐笔成交。部分成交后撤单仍保留已成交数量。资金使用现金结余减冻结资金，不用融资购买力。

## 本地软件联调

```bash
.venv/bin/broker-gateway --state-dir /tmp/bgw-demo init --broker mock --url ws://127.0.0.1:8765/api/gateways/v1/connect
.venv/bin/broker-gateway --state-dir /tmp/bgw-demo pair
.venv/bin/broker-gateway --state-dir /tmp/bgw-demo select-account --account mock-cn
.venv/bin/broker-gateway --state-dir /tmp/bgw-demo run
```

只有 loopback 允许明文 WS。Mock 账户名称始终标注为本地软件测试，不能作为券商 demo 成绩。正式模拟 demo 应选择 `--broker futu` 并由账户持有人登录。

## 开发验证

```bash
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m pytest -q
```

测试使用临时 SQLite、假 HTTP 响应和真实 loopback WebSocket，覆盖临时码配对、凭证撤销、消息续传、重复下单、未知结果核对、断线停单和本地权限。不会访问真实券商账户或发送邮件。

详见 `docs/Protocol.md`、`docs/Architecture_Overview_Diagram.md`、`docs/Futu_WebAPI_Contract.md`。新增函数先维护 `function_schema/`。
