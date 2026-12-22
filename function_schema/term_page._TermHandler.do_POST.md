# term_page._TermHandler.do_POST

## Inputs
同源 /term/confirm，唯一正确 Host、Origin、定长 URL 编码表单、Cookie 和单次随机确认值。

## Outputs
消费绑定到同一预览的本机确认，调用 apply_term 并返回结果。拒绝缺失、过期、重复、越界、跨域、改参请求。异常不回显。

## SQL schema
无直接 SQL。仅通过 term_change 接触本地设置，不持久化确认页会话。
