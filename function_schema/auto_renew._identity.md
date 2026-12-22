# auto_renew._identity

## Inputs
原本机设备配对信息。

## Outputs
只取稳定的平台地址、设备编号和所有者编号，令牌轮换仍须由原设备续配。

## SQL schema
无 SQL，仅读写本机私有配置和配对信息，结构来源 src/broker_gateway/config.py 与 client.py。
