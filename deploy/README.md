# 常驻部署示例

先按根 README 完成本地安装、平台配对、券商授权和只读同步，再决定是否开启策略交易。下面的模板没有自动安装到任何机器。

Linux: 把 `broker-gateway.service` 的 User/WorkingDirectory/ExecStart 改成真实非特权用户和绝对路径；建立该用户独占的 `/var/lib/broker-gateway`（0700）。首次 init/pair/login 必须以同一个用户和 `--state-dir` 执行。`ProtectHome=true` 的示例要求代码与状态位于 /opt、/var/lib，若使用 home 下安装应按实际路径调整约束，不随意开放整个系统。

安装审核后的 unit 并使用 systemd 启停。凭证失效退出码为 78，systemd 禁止自动重启这个状态，避免重复尝试。后台不能完成交互登录，令牌到期时用户在终端运行登录/配对命令，服务随后重启。策略下单不需要 LLM 常开。

macOS: plist 内替换绝对路径，安装为当前用户 LaunchAgent，不能用 root LaunchDaemon 保管个人券商凭证。网络恢复由程序内部处理；示例未开启进程退出后的自动重启，授权到期或崩溃后由用户检查并重新启动，避免无限重试失效凭证。

当前只支持 Linux/macOS 的 POSIX 文件权限。Windows 尚未实现并验证凭证 ACL，CLI 在初始化及任何私有文件读写前拒绝，不提供 Windows 服务安装方案；不能绕过检查或把 chmod 当作 Windows 凭证隔离。

所有源码升级通过目标仓库 `git pull --ff-only`；升级前 pause，备份状态，安装依赖，按既有服务方式重启。不要从另一台设备复制有权下单的状态目录用于并行运行。平台断线报警不能让已经睡眠的电脑继续执行。
