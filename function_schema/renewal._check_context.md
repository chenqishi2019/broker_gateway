# renewal._check_context

## Inputs
Settings、原运行编号、完整授权、续期规则、配对信息、拟定到期时间及是否要求原授权仍有效。

## Outputs
从磁盘复核唯一富途沪深模拟账户、同一运行授权、续期设置、设备配对和期限。若任意不一致则抛 GatewayError。

## SQL schema
无 SQL。读取本机私有 JSON，定义见 src/broker_gateway/config.py。
