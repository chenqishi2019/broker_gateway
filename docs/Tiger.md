# 老虎证券沪深模拟账户只读同步

**当前进度**　已在隔离环境用官方 Python SDK 3.9.5 和模拟 HTTP 回包做离线验证。没有登录券商，尚未通过本人账户联网验收。网关不会为老虎账户提交或撤销任何委托。

## 所需条件

[老虎账户说明](https://docs.itigerup.com/docs/account-type)列明模拟账户支持 A 股。[个人开发者准备工作](https://docs.itigerup.com/docs/prepare)另列 OpenAPI 申请条件，包括开户、入金和签署协议。请先自行确认具备 API 访问资格和 17 位模拟资金账号。不要为了测试额外开户、入金或扩大真实账户授权。

建议优先使用浏览器只读授权。使用旧版签名方式时，个人开发者可能共用同一套 Tiger ID 和私钥访问多个账户。网关的只读限制由本地程序实现，私钥本身可能有更高权限。请本人操作，在受信任的本机私有目录保存，不要交给聊天助手、平台或其他用户。

## 本机准备

在已完成网关安装的仓库目录中执行以下命令，使用**新的状态目录**。不要覆盖富途配置或复用其设备凭证。

```bash
.venv/bin/python -m pip install -e '.[tiger]'
state="$HOME/.local/share/broker-gateway-tiger"
.venv/bin/broker-gateway --state-dir "$state" init --broker tiger --name tiger-paper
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

## 同步口径

- 每轮先用 [get_managed_accounts](https://docs.itigerup.com/docs/accounts) 验证指定 ID 唯一且 `account_type=PAPER`。所有查询都显式指定该账户。账户类型、市场或本地选择有变化时停止发布。
- 从证券段 `S` 的 `CNH` 分币种资产读取余额和可交易现金，差额作为不可用金额。该差额还可能包含委托之外的占用。其他币种、融资购买力和整个账户净资产均不纳入。缺失或不一致时拒绝快照。
- 仅同步沪深 A 股代码段 00、30、60、68 的整股持仓和[活动限价委托](https://docs.itigerup.com/docs/orderinfo)。可卖数量直接用 `salable_qty`，撤单中继续保留挂单。读取委托前后复核资金、持仓和可卖量。未实现历史委托恢复。
- 账户、持仓和活动委托响应必须显式包含 `data.items` 数组。只有返回空数组才能认定空仓或无挂单。列表缺失、格式异常、查询失败或存在非空 `nextPageToken` 时，本轮同步报错，停止发布快照。多页结果暂不支持。
- 离线验证可用 `.venv/bin/python -m pytest tests/test_tiger.py -q`。需同时安装 test、tiger 可选依赖才会执行真实 SDK 解析测试。测试拦截网络与签名，不读取真实凭证。
