# renewal._apply_term

## Inputs
Settings、运行编号、拟定到期时间、原授权与规则、配对信息、适配器工厂和是否重设固定期限。调用方已在本机获得确认。

## Outputs
前后复核原授权和配对，仅向富途核实模拟身份与原登录模式。固定期限做完整模拟账户只读同步，普通续期沿用模拟账户列表核对。成功后在短锁内原子写入新截止并清除目标规则。失败抛 GatewayError。

## SQL schema
无 SQL。本机私有 JSON 经 Settings.set_policy 写入，定义见 src/broker_gateway/config.py。
