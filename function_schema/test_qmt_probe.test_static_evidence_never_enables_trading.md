# test_qmt_probe.test_static_evidence_never_enables_trading

## Inputs

tmp_path、monkeypatch 及两家券商代号，合成 SDK、终端和权限标记。

## Outputs

验证本地静态检查可通过，但不读队列、不载入 SDK、不会授予任何交易或身份状态。

## SQL

无。
