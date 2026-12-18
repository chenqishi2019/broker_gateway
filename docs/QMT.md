# 华泰与中银证券 · MiniQMT 本机检查

先向[华泰证券](Huatai.md)或[中银证券（内地）](BOC.md)确认本人可以使用独立沪深仿真柜台和 MiniQMT 外部接口。**本工具只检查安装文件，不连接账户，也不能启用交易。** [迅投对运行模式的说明](https://dict.thinktrader.net/innerApi/start_now.html)明确指出，选择模拟运行模式不能证明账户接入了仿真柜台。不要用真实账户来尝试。

## 在装有券商终端的 Windows 电脑上运行

1. 只需复制 [qmt_probe.py](../scripts/qmt_probe.py) 到一个空目录，无需安装网关、注册设备或提供密钥。使用 Windows x64 版 CPython 3.12。本脚本也收录 3.10 和 3.11 的文件指纹，覆盖范围见[迅投快速开始](https://dict.thinktrader.net/nativeApi/start_now.html)。
2. 在[迅投官方下载页](https://dict.thinktrader.net/nativeApi/download_xtquant.html)找到 `xtquant_250807`，解压到本地。记下券商终端安装目录，以及解压后直接包含 `xttrader.py` 的 `xtquant` 目录。使用本机固定盘的绝对路径，避开网络盘、快捷方式、符号链接和目录联接。
3. 在脚本目录打开 PowerShell，按券商复制一行，替换示例中的两个路径。若直接在仓库根目录操作，将 `.\qmt_probe.py` 换成 `.\scripts\qmt_probe.py`。

华泰证券

```powershell
py -3.12 -I -S -B .\qmt_probe.py huatai "D:\华泰QMT模拟" "D:\xtquant"
```

中银证券（仅在券商已确认有独立模拟终端时使用）

```powershell
py -3.12 -I -S -B .\qmt_probe.py boci "D:\中银QMT模拟" "D:\xtquant"
```

## 怎么看结果

脚本只向当前窗口打印 JSON。退出码 2 表示命令参数错误，1 表示本机检查有未通过项，0 表示下表的静态证据齐全。无论结果如何，`account_checked`、`simulation_verified`、`execution_enabled` 都为 `false`。券商代号来自命令参数，不能用来识别实际登录机构。

| 结果 | 处理方法 |
| --- | --- |
| `windows_x64` 或 `supported_cpython` 为 `false` | 检查运行脚本的 Python 是否为 Windows x64 CPython 3.10、3.11 或 3.12。macOS 只能做文件核对。 |
| `xtquant_250807` 中出现 `missing` 或 `mismatch` | 检查是否多选了一层目录、解压不完整或 SDK 版本不同。其他版本不能通过这份指纹表，不代表券商接口不可用。 |
| `userdata_mini` 显示 `missing`，队列为 `not_checked` | 核对终端目录，可直接传入其 `userdata_mini` 子目录。投研端的 `userdata` 不能代替它。向券商确认该版本支持极简模式。 |
| `up_queue_xtquant` 显示 `missing` | 若终端还未启动，暂时无法判断权限。若本人已经在已确认的独立仿真终端开启极简模式，仍缺少这个文件，按[迅投常见问题](https://dict.thinktrader.net/nativeApi/question_function.html)联系券商核实函数下单权限。请勿自行创建标记。 |
| `unsafe_path`、`wrong_type` 或 `unreadable` | 检查盘符、文件类型和当前用户读取权限。无需为此脚本授予管理员权限。 |
| `local_checks_ok` 为 `true` | 指定文件匹配，且找到队列标记。标记可能残留，仍需券商确认当前会话的仿真身份、外部程序许可和查询范围。 |

## 核验范围

核对过的官方压缩包 `xtquant_250807.rar` 的 SHA-256 为 `905f645c4c0db2b6f2c598f70c03c2c02eb282c5ceb11b550e63da702e613c2b`。脚本核对六份 Python 源文件和当前版本的 `xtpythonclient` 原生扩展的大小及 SHA-256，未校验其余依赖，无法证明 DLL 可用或 SDK 能加载。官方包初始化时会尝试联网查询更新，脚本不导入该包。

终端目录中只检查指定目录和队列文件的元数据。脚本不打开队列、不列出账户文件、不试写、不启动或登录终端、不调用交易 API，也不会上传报告。本机诊断完成后，仍需独立验收交易网关、仿真身份识别和只读对账。
