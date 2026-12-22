# renewal._binding
提供可选的拟提交策略，用内存视图完成首次授权与自动续期的原子校验。无 SQL。
异常策略集合、非字典账户映射或缺失原授权信息时拒绝，无额外存储访问。

## Inputs
已加载的 Settings 与可选运行编号。

## Outputs
仅返回唯一、已选、已启用且未被拒单的富途沪深模拟运行及有效的原白名单和限额。未指定运行时只允许一个已绑定账户。

## SQL schema
无 SQL。仅访问本机私有目录，文件契约见 src/broker_gateway/config.py。
