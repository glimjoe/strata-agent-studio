# Agent Note: 在无外网命名空间复验 local SDK 路径

Status: implemented

## Problem

第三轮 SDK 独立复跑的复合命令被自动审批以潜在模型数据外发及日志写入为由拒绝。七项测试中四项显式使用 local，另外三项处理合成评分和本地协议描述；拒绝记录没有已发生外发的观测。第三方框架可由环境启用 tracing，local 不能替代完整的环境与网络边界说明。

## Decision

独立验收者在冻结交付 `522dbd4d53caeb07861b6b6e13b0972a20aa5793` 上复验原七项，不修改应用或测试。入口只提供明确环境白名单、新 HOME 和 TMPDIR，清空密钥、不继承代理，并关闭已核对的 tracing 开关。主进程及 SDK 使用本轮新装的三个环境，输入只有固定问题、合成 Git 历史及 GAIA 字符串。

unshare 创建专属 user/network namespace。入口运行测试前核对命名空间改变、内核接口只有 lo、无 IPv4 外网路由；检查失败就停止，不回退宿主网络。AgentScope/CAMEL 的 -I 子进程继承内核边界。strace 跟踪测试及所有后代的网络系统调用和 execve，网络缓冲区参数记原始地址，不输出内容。日志、局部解压的诊断包和辅助入口保留在忽略目录，不增加长期回归框架。

不导入 SDK 的原生 Python 父子进程先验证负对照，确认失败连接会被追踪。Terra 独立审阅入口，再正常申请审批并运行新的受限命令；原被拒绝的未受限命令不重新执行。该验证关联[总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3)。

## Related notes audit

检索 proposed、implemented、rejected 的 SDK、local、外发和审批主题。[两项定向验证](2026-11-28-installation-and-interruption-review.md) 保留第三轮分工与结果，本篇补充受限 SDK 复验方法，不引入其延后的长期工具。[MCP 诊断](2026-11-28-mcp-probe-diagnostics.md) 保留协议请求证据边界，与 SDK 离线执行不同。[WSL 运行](../process/2026-11-28-wsl-runtime-and-verification.md) 记录已有环境，继续保留。

## Alternatives considered

- 仅强调 backend=local 可以说明项目推理分支，但不能封闭主进程继承的 LangSmith 或 OpenTelemetry 配置，故增加环境与内核网络隔离。
- 仅在 Python 中替换联网方法实现简单，但 -I 子进程与其他网络实现不一定经过该方法，不能作为唯一网络边界。
- 仅使用空网络命名空间可禁止外网 IP 传输，但不能区分没有尝试与尝试失败，因此配合覆盖子进程的系统调用追踪和负对照。

## Consequences

原七项在受限环境中通过，正常审批获得明确的数据、网络与写入范围。该方法依赖 Linux/WSL 的命名空间和 ptrace 能力，检查失败时不能直接在宿主网络重试。诊断包从官方 Ubuntu 仓库下载，与断网测试阶段分开。tracing 被显式关闭，本次结论不覆盖其他配置；历史没有网络追踪，不能据此补造以前是否外发的结论。

## Verification

原生负对照记录两个 Python 进程及子进程的一次失败 IPv4 connect。独立 SDK 复跑为 7 项通过、0 跳过、退出码 0。网络记录含两套 SDK 解释器 execve；3 次 IPv6 socket 只绑定 ::1 且均失败，没有 connect、sendmsg 或 sendmmsg；5 次单字节 sendto 与本地 socketpair 相关。没有将它表述为零 socket 或零发送。

长 worker 脚本参数在 trace 中截断，摘要查找完整 worker.py 的计数不能代替两个解释器与模式参数的实际记录。原始日志不重写。审批历史、源码路径、原测试和执行收据见[SDK 隔离复验](../../../../docs/qa/round-003-sdk-followup.md)。
