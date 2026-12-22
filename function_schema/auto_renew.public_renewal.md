# auto_renew.public_renewal

## Inputs
本机 Settings、账户代号、本次读取使用的完整本地授权和富途沪深模拟账户快照。

## Outputs
仅返回 auto_renew 布尔值与 auto_renew_until（UTC ISO 8601 或 null）。核对同一账户、运行、当前选中授权、设备配对和授权摘要。关闭、失配或截止无效时返回 false 和 null。此信息只表示本机续期设置，不改变账户授权、有效期或就绪状态，不发送请求。

## SQL schema
无 SQL。只读 src/broker_gateway/config.py 定义的本机授权与配对。设备、凭证和原始规则不出本机。
