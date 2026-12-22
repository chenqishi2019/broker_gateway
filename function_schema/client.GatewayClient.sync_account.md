# client.GatewayClient.sync_account

## Inputs
本机账户代号及本次连接的设备配对信息。仅本地周期调用，串行执行。

## Outputs
返回原有引擎账户快照。如果续期成功则立即重新同步，使用同一账户重新确认交易就绪。

## SQL schema
复用 ExecutionEngine.snapshot 与 Store 既有对账。SQLite commands(command_id, account_ref, run_id, state, result_json, command_json, created_at)，events(seq,event_type,payload_json,acknowledged)，meta(key,value)，结构来源 src/broker_gateway/store.py Store.__init__。无新表。
