# renewal._deadline
拒绝转换为北京时间时越界的极端日期，输出安全的错误提示。

## Inputs
本机配置中的带时区截止时间。

## Outputs
转换成 UTC datetime，字段缺失、无法解析或缺时区时拒绝。

## SQL schema
无 SQL。仅访问本机私有目录，文件契约见 src/broker_gateway/config.py。
