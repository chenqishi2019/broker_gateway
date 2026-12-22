# renewal.set_fixed_term

## Inputs
Settings、原运行编号 run、整数天数 days（1 至 30）、本人在本机确认前已读取的完整 expected_policy、expected_rule（无则 None）、expected_device 及本机 make_broker 工厂。仅供本机终端或本机确认页使用，严禁从远程报文接收授权、规则或配对。

## Outputs
在原授权有效时按照确认时刻重设模拟授权截止时间并关闭自动续期。成功返回 UTC datetime，失败抛 GatewayError。仅做富途沪深模拟账户只读核对，不提交委托。

## SQL schema
无 SQL。配置、配对与设备信息见 src/broker_gateway/config.py。
