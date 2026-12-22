# auto_renew._fingerprint

## Inputs
当前本机完整交易策略授权字典。

## Outputs
返回规范化 JSON 的 SHA-256 摘要，用于识别授权是否被改动。

## SQL schema
无 SQL，仅读写本机私有配置和配对信息，结构来源 src/broker_gateway/config.py 与 client.py。
