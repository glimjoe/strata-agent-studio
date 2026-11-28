# 第三轮 SDK 隔离复验

日期：2026-11-28。关联 [总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3) 和[独立验收](round-003-acceptance.md)。交付源码为 `522dbd4d53caeb07861b6b6e13b0972a20aa5793`。请求独立验收模型 `gpt-6.1-terra` / `high`；服务端实际模型 ID 未提供。

## 审批与检查范围

先前自动审批拒绝包含真实 SDK 测试的命令，理由是可能向外部模型服务发送测试数据、授权未明确覆盖数据与目的地，且命令写日志；当时没有执行该命令。用户随后要求查清风险并在允许范围内复验。本次另以明确的隔离命令正常申请并获批，未重跑原先被拒绝的未受限制命令。完整拒绝收据保存在本地忽略目录 `.strata/qa/round-003/acceptance/rejection.md`。

只读源码审计显示，四个框架测试显式使用 local 和合成问题，项目通过自定义 Member/Model 与父进程 RPC，没有创建 provider 模型。AgentScope/CAMEL 子进程使用环境白名单并设置 `OTEL_SDK_DISABLED=true`。CAMEL 的 Langfuse 配置默认关闭；AgentScope 默认无 tracing endpoint，项目 worker 不调用其 init。LangSmith tracing 可受上下文或环境启用，AutoGen 可使用全局 OpenTelemetry provider。因而 local 后端本身不能证明所有第三方遥测关闭。静态审计见本地 `.strata/qa/round-003/sdk-followup/terra-static.md`。

原 Luna 日志没有保留完整父进程 tracing 环境或网络系统调用记录，不能判断当时是否实际外发；审批提出的是潜在风险，不是已观察到外发。

原复合命令没有显式说明合成输入范围，也没有清理父进程的凭据、代理与 tracing 环境或限定网络。审批记录没有提供内部判定过程，不能进一步推断它具体如何分类该命令。相关实现见[七项测试](../../tests/test_research_extras.py)、[本地研究分支](../../strata/studio/research.py)、[进程桥接](../../strata/studio/bridge.py)和[SDK worker](../../strata/studio/worker.py)。

## 隔离复跑结果

独立验收者完整阅读隔离入口后，执行获批命令：

```sh
wsl -d Ubuntu-24.04 -- python3 /mnt/d/knowledgeBase/strada/.strata/qa/round-003/sdk-followup/run_isolated_sdk.py --run-tests
```

入口检验源码 HEAD，在新 user/network namespace 内检查仅 `lo` 接口、无 IPv4 路由后启动测试；新 HOME 和临时目录使用白名单环境，空 OpenAI key、无代理，并关闭已知 tracing 开关。测试数据为固定问题、合成 demo_repo 和 GAIA 字符串；无外部模型目的地。原测试文件未修改，使用本轮新安装的三个 Python 环境。`strace -f` 跟踪父子进程及网络系统调用；发送数据参数以原始地址记录，未记录缓冲区内容。此前负对照在同一隔离方法下实际产生一次失败的 IPv4 connect，trace 同时记录父子进程，证明该路径可捕获该类调用。

**PASS：7 项全部通过，0 跳过，退出码 0。** 四个框架及 GAIA、low-code 测试均显示 `ok`。实际输出、隔离配置、命令、manifest 和 `network.strace` 保存于本地 `.strata/qa/round-003/sdk-followup/runs/20261128T090146Z-4f490a65/`。单独的进程检查未发现本次测试或 tracer 遗留进程。

对照原始 trace，而非仅依赖摘要：AgentScope 与 CAMEL 的独立解释器 `execve` 和各自模式参数可见；因 strace 字符串截断，worker 脚本完整路径未在该行显示。记录有 3 次 AF_INET6 socket 和对应绑定 `::1` 失败 `EADDRNOTAVAIL`；没有 `connect`、`sendmsg` 或 `sendmmsg` 调用。有 5 次无目的地址的一字节 `sendto` 调用，邻近 trace 可见 AF_UNIX socketpair，不能将其笼统描述为没有任何 socket 或发送调用。网络命名空间和本次 trace 支持该次受限运行没有观测到外部连接或外发；该结论不追溯先前运行，也不证明其他执行环境无外发。

摘要中的 `worker_execve_calls=0` 只计算完整 `worker.py` 字符串出现次数，受到上述参数截断影响，不能解释为没有运行 SDK 子进程。本次以原始记录中两个完整解释器路径、`-I`、`-B` 和各自模式参数为准；没有修改原始 trace 或摘要。

本次未验证在线模型、全新操作系统、完整套件或浏览器。隔离入口、负对照与原始日志均为本地验收证据，不是产品回归工具。
