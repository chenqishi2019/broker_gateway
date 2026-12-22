# config.Settings.policy_lock

## Inputs
本机 Settings 状态目录。

## Outputs
按需加载 filelock，保留东财独立自检的纯标准库启动方式。提供独占文件锁，串行化策略、配对凭据和续期的最终提交。锁内不执行用户输入或网络请求。

## SQL schema
无 SQL。仅访问本机私有目录，文件契约见 src/broker_gateway/config.py。
