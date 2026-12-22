# auto_renew.configure
也接受本机 authorize 校验后的候选策略和原策略。在原账户、原选择不变且所有校验通过后与续期规则一起写入。无额外 SQL。

## Inputs
本机 Settings、原运行编号及开关，启用时可给北京时间最后有效日。

## Outputs
仅对有效的富途沪深模拟授权设置本机顶层 auto_renew。启用不会立即修改有效期。关闭不依赖登录或配对，保留原有效期。

## SQL schema
无 SQL，仅读写本机私有配置和配对信息，结构来源 src/broker_gateway/config.py 与 client.py。
