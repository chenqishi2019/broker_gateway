# term_page._TermServer.service_actions

## Inputs
单线程本机 HTTP 服务每次轮询。

## Outputs
按单调时间清除失效的内存预览。

## SQL schema
无直接 SQL。仅通过 term_change 接触本地设置，不持久化确认页会话。
