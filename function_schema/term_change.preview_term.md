# term_change.preview_term

## Inputs
原网关 Settings、原运行编号、auto/off/fixed、可选整数天数。

## Outputs
仅预览有效的原富途沪深模拟授权，独立读取本机配对和策略，返回 TermPreview。页面只显示脱敏摘要，原值留在进程内复核，不更改授权。

## SQL schema
无 SQL。配置结构来自 src/broker_gateway/config.py、renewal.py 和 auto_renew.py。
