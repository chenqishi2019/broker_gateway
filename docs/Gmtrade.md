# 掘金线上仿真股票账户（只读）

此渠道接入掘金独立的仿真平台。每个网关只同步本人指定的一个账户，不提供策略绑定、下单或撤单。不要复用正在运行的网关目录或设备凭证。

## 本机要求

1. 使用 Linux x86_64、glibc 和 CPython 3.10，在单独虚拟环境安装网关及 `gmtrade==3.0.6`、`protobuf==3.20.3`、`six>=1.16,<2`。[官方 SDK 文件列表](https://pypi.org/project/gmtrade/3.0.6/#files)没有 macOS 或 Linux ARM 版本。Windows 不在当前网关支持范围。
2. 在[掘金仿真](https://sim.myquant.cn/sim/help)创建专用**股票**账户并设置虚拟初始资金。[官方说明](https://github.com/myquant/paper-trading-doc)列出每名用户两个股票账户的限制。SDK 资金回报不含股票或期货账户类型，尤其空仓空单时无法独立确认，请本人核对账户类型和 ID。
3. 通过本机密钥管理工具将 `GMTRADE_SIM_TOKEN` 和 `GMTRADE_SIM_ACCOUNT_ID` 注入网关进程。只填单个账户 ID。令牌代表掘金用户身份，权限可能超过查询范围。请勿把令牌放在命令参数、聊天、仓库、平台或日志里。网关不把令牌写入配置，重启时仍需本机注入。
4. 选择 `gmtrade` 后按 [README](../README.md) 的只读流程配对并选中账户。先在本机核对账户，再在平台逐项对照掘金页面的可用资金、持仓、挂单和同步时间。不要使用 `authorize` 或测试下单验证连通性。

## 离线自检

安装完成即可检查原生 SDK，无需账号、令牌或配对。

```bash
.venv/bin/broker-gateway channels --broker gmtrade
```

普通 `channels` 仅检查安装情况。显式指定掘金后，网关先检查系统、解释器和依赖版本，再在临时目录启动独立 Python 进程。该进程清空继承环境，关闭标准输入，丢弃 SDK 输出，最多运行 10 秒。在导入 SDK 之前用 [libseccomp](https://github.com/seccomp/libseccomp/blob/main/include/seccomp.h.in) 禁止创建套接字、连接和建立 io_uring。自检只读取版本并试验本地 protobuf 编解码，不调用登录、查询或交易接口。

| `native_status` | 处理方式 |
| --- | --- |
| `ok` | 原生库加载和离线编解码通过。`account_checked` 仍为 `false`，账号和网络尚未验证。 |
| `skipped` | 按 `blockers` 检查系统和依赖版本。 |
| `isolation_error` | 未加载 SDK。检查 Linux 的 `libseccomp.so.2` 及系统是否允许进程安装过滤器。 |
| `invalid_sdk`、`load_failed`、`timeout` | 在独立虚拟环境核对网关安装、依赖和动态库，再重试自检。 |

## 本机查看当日委托与成交

该命令会用本机配置登录仿真服务。先核对已选账户，在同一目录未运行常驻网关时执行。将下方占位值替换为选中账户的 `account_ref`。

```bash
.venv/bin/broker-gateway --state-dir "$HOME/.local/share/broker-gateway-gmtrade" day-activity --account '<account_ref>'
```

- `orders` 列出当天限价委托及累计成交。按[官方委托状态](https://github.com/myquant/paper-trading-doc/blob/master/Python.md#orderstatus---委托状态)查看 `broker_status`，其中 3 为已成，5 为已撤，6 为待撤，8 为拒单，12 为过期。区分部分成交后撤销和完全未成交撤销时，检查 `cum_qty`。通用 `status` 将过期和已撤映射为相同的终态。
- `fills` 仅列出 [ExecType 为 15 的逐笔成交](https://github.com/myquant/paper-trading-doc/blob/master/Python.md#exectype---执行回报类型)。按 `order_id` 关联委托，`exec_id` 标识同一委托内的成交回报。成交量已计入对应委托的 `cum_qty`，不要重复相加。撤单、撤单被拒等通知不会被计为成交。
- 仅查询上海时间当天，输出时间使用 UTC。每条委托和成交都要核对账户、日期及代码。成交还需核对方向、限价和逐笔数量合计。跨日、缺失或重复回报、未知更正事件及两次查询期间发生的成交可能使本次核对失败。请待状态稳定后重新查询。查看明细不会写入平台或改变常规 WSS 快照。

## 数据边界

- 遵循[官方 Python 接口](https://github.com/myquant/paper-trading-doc/blob/master/Python.md)，固定 `api.myquant.cn:9000`，无本地终端或其他地址回退。当前没有核实该原生 SDK 的传输加密和证书校验机制，平台 WSS 只覆盖网关到平台的连接。
- 在临时工作目录中的独立子进程加载固定版本 SDK。每次读取只向子进程的标准输入传入本次账户和令牌。SDK 日志与原始异常不进入协议。SDK 进程级账户状态随查询结束清除，20 秒超时即终止。
- 3.0.6 的 `gmtrade/api/trade.py` 将查询失败与空持仓或空委托均转换为 `[]`，登录也不返回状态。适配器使用该版本同一模块已导入的原生查询函数和 protobuf 请求响应类，显式核对登录及每次查询状态、账户 ID。SDK 升级前须重新核实这些内部接口。任一查询失败、跨账户或数据前后不一致，整份快照停止发布。
- 使用股票账户的 `available`、`order_frozen`、`nav`，现金余额按可用加挂单冻结计算。两次读取资金及持仓核对期间的变化。只接受沪市 60、68 和深市 00、30 开头的六位股票代码，可卖取 SDK 可用和扣除今日持仓、挂单冻结后余量的较小值。
- 只支持日内限价委托，以 `cl_ord_id` 为稳定标识，按 `filled_volume` 和 `filled_vwap` 同步累计成交。待撤仍占用资源。跨日历史请求、缺价的成交、未知状态、重复委托 ID 或非支持品种均返回错误。协议账户快照只转发活动委托。

## 已验证范围

`.venv/bin/python -m pytest -q tests/test_gmtrade.py` 使用虚构账户和离线响应。另校验 [PyPI CPython 3.10 Linux wheel](https://pypi.org/project/gmtrade/3.0.6/#gmtrade-3.0.6-cp310-cp310-manylinux1_x86_64.whl) 的 SHA-256，在隔离目录用模拟原生模块、官方 Python 层和 protobuf 验证资金、持仓、日内委托和成交请求。逐笔验收使用 5 笔虚构委托和 4 笔成交。当前 macOS 环境未加载 Linux 原生库，Linux 网络过滤测试需在目标机器执行。尚未验证用户登录或对照在线账户。
