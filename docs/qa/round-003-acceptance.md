# 第三轮独立验收

日期：2026-11-28。关联 [总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3)。请求模型 `gpt-6.1-terra` / `high`；服务端实际模型 ID 未提供。交付提交 `522dbd4d53caeb07861b6b6e13b0972a20aa5793`；体验基线 `cb359947d1af950d006e018e54615a33b47f0f0a`，交接 `657e64afa8d969204b178195129e32e93d5302c9`。验收源码从本地仓库独立 clone 并检出交付提交。

后续更新：SDK 七项已由同一独立验收者在另行获批的无外网环境中实跑，7 项通过、0 跳过，网络追踪未观察到外发。见[SDK 隔离复验](round-003-sdk-followup.md)。下表保留初次验收时的审批与执行状态，原被拒命令没有重新执行。

## 结果

| 项目 | 结果 | 证据与边界 |
| --- | --- | --- |
| 交付范围 | PASS | 比较上述体验基线和 `67ef3abaec81e1c6b9b20b497c8ff7abd60c543d`：应用、测试、脚本和依赖无变更，交付为文档与笔记。 |
| 三套环境 | PASS | 分别运行主环境、AgentScope、CAMEL 的 `python -m pip check`，均报告 `No broken requirements found.`。三份 `pyvenv.cfg` 均为 Python 3.12.3、`include-system-site-packages = false`，`sys.prefix` 和包目录对应本轮安装环境，非根目录旧 `.venv`。复用本轮安装的三个环境及现有 WSL、pip 缓存。AgentScope 由安装器创建；CAMEL 按声明和约束手工创建后链接。 |
| 独立 SDK 七项复跑 | BLOCKED | 自动审批拒绝包含真实 SDK 测试的命令，理由是可能向外部模型服务发送测试数据，授权未明确覆盖数据和目的地，且命令写日志；没有换方式重跑。只核对原 Luna 日志显示 7 项通过、无跳过，测试源码四个框架使用 local 并检查引文及 `framework.completed`。这不是本验收者独立执行的结果。完整拒绝命令和原文见本地忽略目录 `acceptance/rejection.md`。 |
| local 研究 | PASS | 独立启动 Studio，空 `OPENAI_API_KEY`、不存在的 `--key-file`、`--port 0`，`configured=false` 且 HEAD 为确切交付 SHA。研究 `ab21b53950424cfe9d4663b4575a2ae4` completed，有回答和四条引文。无在线模型、web 或实时资料。 |
| 训练 SIGKILL 恢复 | PASS | 独立合成任务 `7242a7a812254adaa507b0a47c228f63` 为 running 且 `train.metric` 已持久化后，核对 PID、PGID、cwd、argv 和 state，发送 SIGKILL，退出 -9。同状态重启为 interrupted，保留 ID、request、HEAD 和已有事件；人工 resume 记录 `from_start`，completed、权重存在，predict 返回非空结果。重启进程经身份核对后 SIGTERM 清理，退出 -15。未注入训练代码。 |
| 研究 SIGKILL 证据 | PASS（核对） | 未重新执行。核对原收据：中断前已完成 `search_sources`，`commit_history` 调用前受控阻塞；恢复后事件 `checkpoint.replay` 的 `dd4195424f` 与只读 SQLite 中该任务 checkpoint ID 相符，后续执行 `commit_history` 并完成；SQLite integrity_check 为 ok。该受控实验不证明外部副作用恰好执行一次。 |
| 文档检查 | PASS | `npm run verify-notes`、`git diff --check` 通过；本轮相关 Markdown 的 60 个本地链接目标存在，未独立校验全部锚点。 |

控制器和原始收据位于本地忽略目录 `.strata/qa/round-003/acceptance/`，其中 `controller.py`、`receipts.jsonl` 和服务日志记录独立实跑。控制器沿用文件名 `independent-training-sigterm`，实际信号以收据 `SIGKILL` 和退出码为准。研究原始记录见 [恢复报告](round-003-recovery.md)，安装和处置分别见 [安装报告](round-003-installation.md)、[审核报告](round-003-triage.md)。

未覆盖全新操作系统、在线模型、浏览器、全量测试、CAMEL 安装器普通目录完整路径、自然崩溃频率、其他中断时点、旅行/评测恢复或跨设备迁移。主环境和 AgentScope 原安装 shell 退出码未留存；首次后台启动与首次预测超时的原因均未确定。
