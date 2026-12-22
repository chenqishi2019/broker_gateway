# term_page._TermHandler.do_GET

## Inputs
仅限本机 /term，严格解析 run、mode 及仅 fixed 可用的 days。

## Outputs
返回本机预览与有界短期随机单次确认和独立 HttpOnly Cookie。失败时无凭证或异常细节，不执行任何授权变更。

## SQL schema
无直接 SQL。仅通过 term_change 接触本地设置，不持久化确认页会话。
