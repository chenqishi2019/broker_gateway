# term_page.serve_terms

## Inputs
本机网关 Settings、make_broker、关键字端口（默认 60356，隔离测试用 0）。

## Outputs
上下文管理器启动仅监听 127.0.0.1 的独立 HTTP 线程，返回实际端口。端口不可用时仅告警并返回 None。退出时关闭服务并丢弃预览。

## SQL schema
无直接 SQL。仅通过 term_change 接触本地设置，不持久化确认页会话。
