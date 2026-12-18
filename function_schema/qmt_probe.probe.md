# qmt_probe.probe

## Inputs

broker 为 huatai 或 boci。terminal 为指定的安装路径或 userdata_mini，sdk 为解压后的 xtquant 路径，均为 Path。

## Outputs

返回可序列化本地静态核对结果，涵盖 CPython/Windows、指定版本 SDK 关键文件和终端标记。local_checks_ok 只表示静态项目通过。account_checked、simulation_verified 和 execution_enabled 恒为 false。不载入 SDK，不读账户，不联网。无效券商抛 ValueError。

## SQL

无。
