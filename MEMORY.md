# Gateway maintenance notes

- 2026-12-22 在[实盘页面调整期限](README.md#在实盘页面调整期限)，仅本机确认后更新。回归用 tests/test_term_page.py、tests/test_term_change.py。系统代理切换后 WSS 重连退出时检查 python-socks 和 httpx 的 socks 依赖，按原服务方式重启，勿改设备或账户。

- 2026-12-22 [固定天数](README.md#改成固定天数) 用本机确认页或 `renew --set-term --days N --run ID`，按确认时刻起算并关闭原自动续期。默认 renew 仅延长。用 `.venv/bin/python -m pytest -q tests/test_renewal.py` 回归并发变更保护和本人终端确认。
- 2026-12-22 富途沪深模拟授权期限在[账户快照](docs/Protocol.md#renewal-display)中只回报本期截止、续期开关和可选最终期限。旧版缺少开关时状态未知。用 `.venv/bin/python -m pytest -q tests/test_auto_renew.py` 验证续期、终期、错配与隐私保护。

- 2026-12-22（feedback）用户说自动授权时需要网关在本机周期同步中自行续期，避免每周手动确认。见[开启自动续期](README.md#开启自动续期) 和 `tests/test_auto_renew.py`。仅限本人已允许的原富途沪深模拟运行，独立于富途登录刷新及设备续配。

- 2026-12-22 富途沪深模拟 [给原策略续期](README.md#给原策略续期) 用本机 renew 先预览，核对策略截止日、设备凭证和富途登录刷新期限。测试用 `.venv/bin/python -m pytest -q tests/test_renewal.py tests/test_futu.py tests/test_transport.py` 和 `.venv/bin/python -I -S -B scripts/emquant_probe.py --demo`。后者要求共用配置模块可在无第三方包时导入。

- 2026-12-19（feedback）用户需要一眼知道发什么、发给谁。[让本地助手安装](README.md#让本地助手安装) 对应平台的“复制这段话”，短文直达[公开安装指南](.agents/skills/broker-gateway/SKILL.md)。接入、诊断和离线演练分开。本人完成敏感步骤，首次只读启动前核对所有账户无运行绑定且交易开关关闭。

- 2026-12-18 [东财掘金本机自检](docs/Emquant.md) 先用 `python3 -I -S -B scripts/emquant_probe.py --demo`，无需安装 SDK。只核对本人选择的仿真输出子目录。文件不证明在线或仿真身份，禁止开启文件单输入或复用其他渠道的配对。

- 2026-12-17 先运行 `channels`，区分官方文件检查、离线 SDK 验证和本人账户联调。支持条件及文档索引见[渠道清单](docs/Channels.md)，包括[老虎](docs/Tiger.md)、[掘金线上仿真](docs/Gmtrade.md)、[华泰](docs/Huatai.md)、[中银](docs/BOC.md)、[中泰](docs/XTP.md)、[东财](docs/EMT.md)、[妙想](docs/Miaoxiang.md)和[同花顺](docs/SuperMind.md)。每渠道使用独立状态目录，试用渠道不授权写入。

- 2026-12-15 同一 WebAPI 登录只列行情与自选列表权限时，已实测一次沪深模拟下单、撤单成功，零成交。勿要求用户选择真实综合账户。首次接入只同步，另行确认自动模拟范围后才可在原授权命令加 `--futu-cn-simulate`，详情见 [实测与权限边界](docs/Futu_WebAPI_Contract.md#consent-and-discovery) 和 [本地授权步骤](README.md#可选操作--让策略使用模拟账户)。

- 2026-12-15 富途登录或刷新可能改变权限。已开启的运行同步后在权限不足时报告 `auth_required`，发往券商前再校验本次凭证。测试用 `.venv/bin/python -m pytest -q tests/test_futu.py`，见 [WebAPI 说明](docs/Futu_WebAPI_Contract.md)。

- 2026-12-15 只读验收发现模拟账户可查询但授权只列行情和自选列表权限。先用 `doctor` 区分查询结果、交易权限、自选列表写权限和账户范围。禁止用授权开关或下单试权限。详见 [授权字段](docs/Futu_WebAPI_Contract.md#consent-and-discovery) 与 [本人核对步骤](README.md)。

- 2026-12-12: Architecture and wire contract are docs/Architecture_Overview_Diagram.md and docs/Protocol.md. The platform uses user-owned outbound WSS, one-time pairing and per-device reconnect tokens. Futu is the documented HTTP WebAPI simulation adapter, not OpenD; official field mappings are docs/Futu_WebAPI_Contract.md. No real broker account validation or trades were performed during implementation.
- Local select-account is read-only. First authorize changes binding_epoch 1→2, same-run pause/reauthorize keeps it. Unknown outcomes block new orders. Cancellations retain cumulative partial fill quantities. Platform pause cannot resume locally disabled trading.
- 2026-12-15: For CN simulation, reserve remaining cash, sellable shares and position capacity per order. Preserve broker net amounts and block uncertain outcomes until reconciliation. See [order reservations](docs/Protocol.md#order-reservations) and run `.venv/bin/python -m pytest -q tests/test_execution.py` with isolated fixtures.
- 2026-12-15: Verify CN settlement and complete fills using `test_settlement_hold_survives_restart` and `test_incomplete_fill_recovery`. Keep the daily no-sale observation in SQLite `meta`. Require a positive average price for traded shares before accepting terminal reports.

- 2026-12-12: Validation: 34 local behavior tests plus the platform real FastAPI/uvicorn integration test passed with isolated Mock data (pair/resume, heartbeat, snapshot/order result ordering, duplicate command, revoke). Pair renewal uses owner.id and the original gateway_id, preserving command/event history. Never clear ledger.db to repair UNKNOWN or cursor mismatch.

- 2026-12-12 review correction: Runtime support is Linux/macOS only. POSIX chmod/fchmod does not establish Windows credential ACL isolation; reject unsupported OS before private IO rather than advertising unverified Windows support (README and config.ensure_supported_platform). Cancellation of known local orders remains available when new-order authority is paused/expired or account synchronization is unavailable; connection, identity and TTL checks still apply.

- 2026-12-14: The earlier inline setup crowded the live dashboard. Use the separate “券商账户” page (`/gateways`) under “实盘” for “添加券商账户”, connection maintenance and alerts. From “实盘” (`/live`), follow “启动实盘” → “选择券商账户” → “用此账户” → “确认绑定” → local authorization → “启动运行”. Follow [README.md](README.md) for the exact steps. Preserve the existing device identity. Balance and position sync does not grant trading authority.

- 2026-12-14 用户希望由没有开发上下文的助手实际试装。公开 HTTPS 下载安装，无需 GitHub 身份。先验证本机已有 Python 3.10+ 并检查 doctor 的 transport 字段。富途牛牛登录、网关 WebAPI 授权、平台配对与账户同步分别核对。首次只查询，不启动策略。见 [本机安装步骤](README.md) 和 [助手指引](.agents/skills/broker-gateway/SKILL.md)。

- 2026-12-15（feedback）授权页没有模拟账户选项，避免让人误选真实综合账户。先核对查询权限和账户范围，授权后再通过模拟账户接口查找 A 股。范围不明即停。见 [README 第 2 步](README.md) 和 [富途接口说明](docs/Futu_WebAPI_Contract.md)。

- 2026-12-15 平台重启时 WebSocket 握手可能短暂返回 502。websockets 16.1.1 通过 InvalidStatus 报告，已在原地址退避重连。回归命令为 `.venv/bin/python -m pytest -q tests/test_transport.py -k handshake_retry_policy`，见 [握手中断处理](docs/Protocol.md#interrupted-upgrades)。
- 2026-12-15 断线过期指令仅在原事件账本连续、期限已过且无本地命令时确认未提交。参见 [verify_expired](docs/Protocol.md#expired-deliveries-across-connections) 和 tests/test_expiry_verification.py。

- 2026-12-18 老虎只读 OAuth：见 [Tiger](docs/Tiger.md)。3.9.5 默认请求全部权限，登录和刷新必须检查实际返回的 scope，不能用 SDK 推算值确认授权。
- 2026-12-18 多渠道联调见 [Tiger](docs/Tiger.md#模拟策略专用网关)、[掘金](docs/Gmtrade.md) 和 [Windows QMT](docs/QMT.md)。原老虎只读凭证与独立 PAPER 目录不得混用。订单回执冲突按未知处理，撤单核对原单且等终态。掘金 day-activity 为本机独占只读查询。环境检查不能证明模拟账户可用。
