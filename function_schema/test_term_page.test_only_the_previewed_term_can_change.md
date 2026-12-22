# test_term_page.test_only_the_previewed_term_can_change

## Inputs
本机服务、固定期限及模拟的异步执行。

## Outputs
确认页只传递预览时锁定的固定天数，拒绝 POST 改参。

## SQL schema
无直接 SQL。仅使用临时本机服务、合成数据与测试替身。
