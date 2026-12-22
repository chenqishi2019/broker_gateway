# renewal.renew
续期的输入和输出都必须连接终端，预览无此限制。非交互输入或重定向输出时不展示确认提示，不执行任何写入。
确认前展示本机配置中平台设备和券商刷新期限（若有）。读取配置文件见 config.py 和 oauth.py。缺少刷新期限时不推断，券商登录有效性由查询账户时的令牌决定。

## Inputs
原 Settings、本机 CLI 参数 days（1 到 30）、run、preview，以及券商工厂。

## Outputs
显示脱敏授权摘要及北京时间新旧截止，预览不联网。仅本人终端输入续期后查询模拟身份与登录权限，在短锁内复核绑定、完整策略与设备，仅延长 authorization_expires_at。不更改授权开关、交易账本或触发订单，失败不写策略。

## SQL schema
无 SQL。仅访问本机私有目录，文件契约见 src/broker_gateway/config.py。
