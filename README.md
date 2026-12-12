# Broker Gateway

用户自管的券商交易网关。平台计算策略，本机保存券商凭证、维护账户状态，并在本地批准的范围内执行订单。

**当前版本支持富途 WebAPI 模拟交易和独立本地 Mock 测试。真实交易尚不支持。** Mock 只用于软件联调，不代表券商撮合。富途适配器已按官方接口实现并用 HTTP fixture 验证，仍需账户持有人完成实际账户授权和模拟交易验收。

## 安装

要求 Python 3.10+、Git，当前仅支持 Linux/macOS。Windows 尚不支持：尚未实现并验证 Windows 凭证 ACL，程序会在初始化或读写配置、凭证前明确拒绝。仓库为私有仓库，用户需要自己的 GitHub 访问权限。不要复制平台管理员的 GitHub 凭证、Deploy key 或配置目录。

```bash
git clone https://github.com/chenqishi2019/broker_gateway.git
cd broker_gateway
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/broker-gateway init --name my-gateway
```

状态目录默认 `~/.local/share/broker-gateway`，配置和凭证使用 POSIX 0600、目录使用 0700 限制本地访问；通过放在子命令前的 `--state-dir /path` 设置独立目录。

从平台 [“实盘”](https://121.41.55.206/live) 开始：先选择策略，再选择“券商模拟”，在第三步执行账户区域点击“添加账户”。接入向导直接在当前实盘页面展开，按“安装本地网关 → 临时码配对 → 本机登录并同步 → 确认账户”四步完成后，继续为该策略选择账户。安装说明可复制给 Codex 或其他本地助手，配对码和券商登录仍由用户本人在本机输入。已有配对设备可直接继续登录并同步，不需要新建设备。

“实盘”下的 [“交易账户”](https://121.41.55.206/gateways) 子页面用于查看账户绑定、连接维护和断线通知，也保留独立添加账户的入口。

连接地址 `wss://121.41.55.206/api/gateways/v1/connect`。2026-12-12 已完成可信 IP 证书和公网 WSS 握手验证；后续以页面显示的地址及启用状态为准。公网只接受 WSS，证书正常校验，程序没有“关闭验证”选项。需要使用其他平台入口时在首次初始化加 `--url ...`。不能在 URL 后附加配对码。公网协议可用不代表券商模拟账号已验收，仍须本人本地授权。

## 配对及本地券商登录

1. 在实盘执行账户区域展开的添加向导中，进入“临时码配对”，创建 10 分钟有效的临时码；也可从“实盘 → 交易账户”的添加入口进入同一向导。
2. 执行下面命令，在隐藏输入提示中输入码，不把码贴到命令参数、Git 或 LLM 对话。
3. 核对程序显示的平台账号归属。

```bash
.venv/bin/broker-gateway pair
.venv/bin/broker-gateway login-futu
.venv/bin/broker-gateway accounts
```

`login-futu` 启动本地 `localhost:60355/callback`，打开富途官方 OAuth PKCE 页面。用户自行登录并选账户、`trade:read` / `trade:write` 权限，程序在本机换取和保存令牌。它不会把券商密码、访问令牌或刷新令牌交给平台。用户 VPS 上运行时，可用用户自己配置的 SSH 端口转发将本机 `60355` 转发至 VPS 的 `127.0.0.1:60355`，再在本机浏览器授权；不能把回调监听到公网。

访问令牌按官方期限刷新，刷新令牌不因刷新延长，默认约 14 天后需要重新执行本地登录。设备连接令牌由平台单独管理，默认 30 天有效；到期需在平台为原网关生成续配码，再本地执行 `pair`。续配保留同一网关 ID、本地账本及账户授权；不要删除状态目录或改用新设备码重建旧账户。程序不会把 HTTP 错误正文或令牌写入日志。

## 从只读同步到模拟执行

先选择账户，允许平台读取该账户的资金、持仓和订单，交易仍关闭：

```bash
.venv/bin/broker-gateway select-account --account <本地accounts命令返回的账户ID>
.venv/bin/broker-gateway run
```

在另一个终端可以执行 `status`。实盘页的接入向导确认新账户同步后，点击“使用这个账户”，即可继续当前策略的券商模拟运行设置并创建运行，取得 `run_id`，再本地授权。已有账户也可直接在 [“实盘”的券商模拟执行账户区域](https://121.41.55.206/live?channel=broker) 选择；无需先离开实盘进入账户管理。账户接入只完成同步，不会自动创建运行或开始交易。以下参数需要按自己的意图填写，不是默认同意交易：

```bash
.venv/bin/broker-gateway authorize \
  --account <账户ID> --run <平台run_id> \
  --symbols SZ.000001,SH.600000 \
  --max-order 10000 --max-daily 20000 --max-position 50000 \
  --lot-size 100 --tick-size 0.01 --days 7 --enable-trading
```

本地授权完成且同步状态就绪后，返回 [“实盘”的券商模拟渠道](https://121.41.55.206/live?channel=broker) 启动对应运行；运行创建、启动和停止都在实盘页面操作。

- 一账户只授权一个运行；首次只读账户代次为 1，首次绑定运行自动增至 2，同一运行暂停后重新授权保留代次。换运行必须先处理旧挂单/未知订单，且平台要支持对应迁移。
- 当前只支持普通股票限价 BUY/SELL。标的必须在明确的本地白名单；禁止融资和做空。
- `max-order` 为单笔委托金额；`max-daily` 为市场当地交易日的累计委托金额（已成交、未知结果及已取消委托仍保守计入，明确拒绝/过期不计）；`max-position` 为账户持仓价值上限。
- 首版同一账户只有一笔未终结委托时就不接下一笔新单，仍允许撤销本运行的已有订单。这减少重复预留与券商状态延迟造成的超额风险。
- 沪深默认 100 股一手；港股必须提供该标的正确交易单位/价位规则。一个本地账户策略若有不同手数的港股，需要后续逐标的规则扩展，当前不应混用不同交易单位。
- 选择账户意味着平台能看到该账户相关数据；凭证保存在用户侧不代表平台完全没有交易权。平台仍可在本地授权范围内下单。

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
