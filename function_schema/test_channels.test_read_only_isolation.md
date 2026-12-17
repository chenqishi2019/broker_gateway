# test_channels.test_read_only_isolation

## Inputs / Outputs

独立临时状态，模拟账户读取和网关授权。验证老虎与掘金可选择并只读同步，拒绝伪造权限、新单和撤单，禁止将其他账户快照发出。

## SQL

测试仅用 tmp_path 隔离 Store.__init__ 创建的 commands、events、meta，模拟事件和指令写入同 ExecutionEngine.handle。
