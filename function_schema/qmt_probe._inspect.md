# qmt_probe._inspect

## Inputs

显式本地绝对路径 path。directory 表明目标是否为目录，fingerprint 可选，限官方 xtquant_250807 已知文件的字节长度和 SHA-256。

## Outputs

返回 present、matched、missing、mismatch、wrong_type、unsafe_path 或 unreadable。排除链接、重解析点和 Windows 非固定盘。仅哈希指定的 SDK 文件，终端路径只查元数据，不枚举目录，不回显路径。

## SQL

无。
