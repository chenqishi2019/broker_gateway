# 老虎证券沪深模拟账户

**当前进度**　已在隔离环境用官方 Python SDK 3.9.5 和模拟 HTTP 回包做离线验证。没有登录券商，尚未通过本人账户联网验收。初次接入建议先用只读模式。本人明确需要运行模拟策略时，按[模拟策略专用网关](#模拟策略专用网关)另建配置。两种模式均不支持真实资金。

## 所需条件

[老虎账户说明](https://docs.itigerup.com/docs/account-type)列明模拟账户支持 A 股。[个人开发者准备工作](https://docs.itigerup.com/docs/prepare)另列 OpenAPI 申请条件，包括开户、入金和签署协议。请先自行确认具备 API 访问资格和 17 位模拟资金账号。不要为了测试额外开户、入金或扩大真实账户授权。

建议优先使用浏览器只读授权。使用旧版签名方式时，个人开发者可能共用同一套 Tiger ID 和私钥访问多个账户。网关的只读限制由本地程序实现，私钥本身可能有更高权限。请本人操作，在受信任的本机私有目录保存，不要交给聊天助手、平台或其他用户。

## 只读同步

首次安装时，在独立的网关目录中使用**新的状态目录**。把示例地址替换成平台提供的 WSS 地址。助手已完成初始化时沿用原目录和地址，跳过本步骤。不要覆盖富途配置或复用其设备凭证。

```bash
state="$HOME/.local/share/broker-gateway-tiger"
.venv/bin/python -m pip install -e '.[tiger]' &&
.venv/bin/broker-gateway channels --broker tiger
```

确认自检没有阻塞项，继续在同一个终端执行下列命令，等待返回 `transport=handshake_ok` 后再登录。

```bash
.venv/bin/broker-gateway --state-dir "$state" init --broker tiger --name tiger-readonly --url '替换为平台显示的 WSS 地址' &&
.venv/bin/broker-gateway --state-dir "$state" doctor
```

### 方式一：本人在本机浏览器授权（推荐，待账号实测）

在自己的交互终端运行。账号只通过隐藏提示输入，不放入命令或聊天。

```bash
.venv/bin/broker-gateway --state-dir "$state" login-tiger
```

首次输入开发者中心的 **17 位 PAPER 模拟账号**。核对老虎官方页面，只选该模拟户和查询权限。如果要求真实账户或交易写入，取消。网关只请求 `api.basic:read`、`api.account:read`、`api.trade:read`。SDK 3.9.5 默认会请求全部支持的权限，含交易写入，请勿以 SDK 默认登录代替本命令。授权或刷新返回的权限不明确或不匹配时停止查询。授权后还需老虎返回对应 PAPER 身份才会显示核验成功。此操作不配对、不选择平台账户、不下单。

[个人 OAuth 授权](https://docs.itigerup.com/docs/authentication)最长 15 天。到期或撤销后，先停止该目录的网关，再用同一命令重新授权。新账户或从签名方式切换请另建独立目录，避免覆盖旧凭证。要撤销授权，在老虎开发者中心管理应用。

### 方式二：原有签名配置

在本地私有编辑器创建状态目录中的 `tiger.json`，目录权限为 0700，文件权限为 0600。请自行填入以下字段。所有值都使用 JSON 字符串。

| 字段 | 本机填入内容 |
|---|---|
| `paper_account` | 老虎开发者页面显示的 17 位 Paper 账号 |
| `tiger_id` | 个人开发者 Tiger ID |
| `private_key` | 官方配置中的 `private_key_pk8` 值，单行 Base64 |
| `token` | 仅需要时填写，例如 TBHK 用户。到期后本人在本机更换 |

不支持机构密钥。网关不读取其他目录的老虎配置，拒绝继承 `TIGEROPEN_*` 环境变量。固定使用官方 SDK 默认 HTTPS 地址，关闭动态选域、签名模式自动令牌刷新和 SDK 日志。

### 核对并选择账户

运行时会同时核对已安装的包版本和实际导入的 SDK 版本，均需为 3.9.5。该版本的查询方法会把部分缺失的列表转为空数组，且活动委托接口会丢弃下一页标记。网关在本机客户端的 `_TradeClient__fetch_data` 中先核验回包，再交给 SDK 转换。升级 SDK 时需重新检查该入口，并通过下方离线测试后再更换版本。

在自己的终端核对账户。输出包含完整账户信息，请勿转发。

```bash
.venv/bin/broker-gateway --state-dir "$state" accounts
```

本机确认目标是老虎 `SIMULATE/CN` 后，如本人同意向平台同步该账户信息，按 [README](../README.md) 的配对、选择和运行步骤操作。每条命令都加相同的 `--state-dir "$state"`，跳过富途登录。保持交易关闭，在平台核对脱敏账号、可用资金、持仓和最近同步时间。若不能确认模拟账号，停止接入。

## 只读模式同步口径

- 每轮先用 [get_managed_accounts](https://docs.itigerup.com/docs/accounts) 验证指定 ID 唯一且 `account_type=PAPER`。所有查询都显式指定该账户。账户类型、市场或本地选择有变化时停止发布。
- 从证券段 `S` 的 `CNH` 分币种资产读取余额和可交易现金，差额作为不可用金额。该差额还可能包含委托之外的占用。其他币种、融资购买力和整个账户净资产均不纳入。缺失或不一致时拒绝快照。
- 仅同步沪深 A 股代码段 00、30、60、68 的整股持仓和[活动限价委托](https://docs.itigerup.com/docs/orderinfo)。可卖数量直接用 `salable_qty`，撤单中继续保留挂单。读取委托前后复核资金、持仓和可卖量。只读同步无需历史委托恢复。
- 账户、持仓和活动委托响应必须显式包含 `data.items` 数组。只有返回空数组才能认定空仓或无挂单。列表缺失、格式异常、查询失败或存在非空 `nextPageToken` 时，本轮同步报错，停止发布快照。多页结果暂不支持。
- 离线验证可用 `.venv/bin/python -m pytest tests/test_tiger.py -q`。需同时安装 test、tiger 可选依赖才会执行真实 SDK 解析测试。测试拦截网络与签名，不读取真实凭证。

## 模拟策略专用网关

**尚待本人账户验收。** 只查看资金、持仓或挂单请使用前面的只读模式。要运行模拟策略需单独创建 `tiger_paper` 设备。不要修改原有 `tiger` 或富途的配置，也不要对同一账户启动两个执行服务。首次绑定使用有可用现金、空仓且无挂单的专用模拟户。

1. 在隔离的安装目录和虚拟环境运行。把示例地址换成平台提供的 WSS 地址。已初始化的目录跳过 `init`。此时尚未登录，`doctor` 只需确认 `transport=handshake_ok`。

```bash
state="$HOME/.local/share/broker-gateway-tiger-paper"
.venv/bin/python -m pip install -e '.[tiger]' &&
.venv/bin/broker-gateway channels --broker tiger_paper &&
.venv/bin/broker-gateway --state-dir "$state" init --broker tiger_paper --name tiger-paper --url '替换为平台显示的 WSS 地址' &&
.venv/bin/broker-gateway --state-dir "$state" doctor
```

2. 本人在终端隐藏提示中输入 17 位 PAPER 模拟资金账号。仅当官方授权页能明确限定这一个模拟户时继续。若有真实账户、多个账户或授权范围不明确，请取消。不要分享终端输出。核对 `accounts` 显示唯一的 `tiger_paper`、`SIMULATE`、`CN` 账户。

```bash
.venv/bin/broker-gateway --state-dir "$state" login-tiger --paper-trading &&
.venv/bin/broker-gateway --state-dir "$state" accounts
```

3. 本人同意同步后，在“券商账户”添加新设备。保持相同的 `state`，按[渠道说明](Channels.md)第 4 至 6 步配对、选择账户并运行。确认同步的可用现金、持仓和委托与老虎一致。登录与配对都不会授权策略下单。
4. 在“启动实盘”中选择该模拟账户，核对运行编号。本人确认股票白名单、单笔上限、日累计上限、总持仓上限及有效期后，在本机独立目录按页面指引执行 `authorize`，显式提供 `--enable-trading`。不要加富途参数。平台未提供对应入口时等待平台升级，勿改渠道名或手工写配置。回到运行页，核对账户与运行就绪后再启动。暂停新单不会撤销已有订单。

### 执行与核对

- [公开权限清单](https://openapi-oauth2.tigerfintech.com/.well-known/oauth-authorization-server)列有交易写入。仅专用网关向三项读取权限额外加入 `api.trade:write`。登录、载入和刷新均检查精确权限。授权先保存在本机临时目录，通过不带账户过滤的唯一 PAPER 核验后启用。失败时不替换旧授权。误选真实账户应立即在老虎开发者中心撤销该应用授权。未确认官方授权页能否对当前用户单独授予 PAPER 写权限。
- 每次提交前核验[合约](https://docs.itigerup.com/docs/get-contract)和[订单预览](https://docs.itigerup.com/docs/orderinfo)，只接受沪深 A 股、CNH、整手、当日限价。必须取得正数防重序号且预览明确通过。仅在最后一次租约和本地授权核对通过后[提交](https://docs.itigerup.com/docs/place-order)。禁止写入重定向和自动重试。预览、下单受理、成交是三个独立状态。
- 回执使用全局订单 ID。撤单前要求本地原单、当前活动单的标记、方向、价格、股票和数量相符。只收到撤单回执时继续保留占用。撤成后按累计成交和券商回读同步持仓与可用资金。原单的成交数量不因撤单归零。
- 历史委托按最早未完结的原单时间分页查询，最多 100 页，每页 300 条。只按全局 ID 或唯一的 `bgw:` 指令标记核对。回执不明、重复标记、分页冲突、状态不一致时停止放行新单，保留原账本。仅当[明确参数或权限拒绝](https://docs.itigerup.com/docs/error-code)且无结果数据时直接判拒，不能确认是否创建订单的错误保留待核对状态。若老虎未返回标记而原单 ID 也丢失，需人工核对，不可补发。
- 自检命令为 `.venv/bin/python -m pytest -q tests/test_tiger*.py tests/test_login_tiger.py`。安装 test、tiger 可选依赖，使用虚构授权和 HTTP 回包，未向券商发单。
