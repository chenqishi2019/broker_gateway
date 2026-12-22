# term_page._confirmation

## Inputs
TermPreview 和临时随机确认值。

## Outputs
确认页仅展示脱敏模拟账户、原运行编号、持仓和资金限额、标的数、本期与待选期限，提交按钮只携带单次随机值。

## SQL schema
无直接 SQL。仅通过 term_change 接触本地设置，不持久化确认页会话。
