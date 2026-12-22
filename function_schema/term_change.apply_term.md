# term_change.apply_term

## Inputs
原网关 Settings、由本机确认页保留的 TermPreview、make_broker。

## Outputs
确认时再验配对、运行、原授权、续期选择。固定期限由 set_fixed_term 验证，开关只改本地 auto_renew。异常中止，成功返回 None，不下单。

## SQL schema
无 SQL。配置结构来自 src/broker_gateway/config.py、renewal.py 和 auto_renew.py。
