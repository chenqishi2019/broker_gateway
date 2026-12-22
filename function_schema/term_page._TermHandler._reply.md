# term_page._TermHandler._reply

## Inputs
HTTP 状态、中文标题、安全 HTML 片段、可选确认 cookie。

## Outputs
发送固定响应头、长度和 HTML，禁止跨域嵌入、外部脚本、缓存与跨站引用。

## SQL schema
无直接 SQL。仅通过 term_change 接触本地设置，不持久化确认页会话。
