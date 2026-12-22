# term_page._TermHandler._trusted_host

## Inputs
当前请求 Host 及本机监听端口。

## Outputs
仅允许唯一 127.0.0.1:实际端口 Host。拒绝转发编码。

## SQL schema
无直接 SQL。仅通过 term_change 接触本地设置，不持久化确认页会话。
