# Agent Note: 使用现有 WSL2 承载本地运行与完整验收

Status: implemented

## Problem

当前项目的 Git 读取依赖 Unix 子进程管道监听，Studio 依赖 fcntl 文件锁。原生 Windows 无法完成运行和验收；本机已有 Ubuntu 24.04 的 WSL2，但尚未安装项目主依赖、隔离框架和 Linux 浏览器。用户需要填写个人密钥，并先用本地策略验证，再补跑完整测试。

## Decision

使用现有 Ubuntu 24.04 与 Python 3.12。主环境和两个框架环境放在 Linux 文件系统的 `~/.local/share/strata/strada-wsl-envs/`，项目中的 `.venv` 和 `.strata-envs` 分别链接到主环境和框架目录，保留已有命令及框架发现路径。

安装 CPU 版 PyTorch、requirements-studio.txt、独立 A2A 客户端及现有脚本声明的 AgentScope/CAMEL 版本。浏览器验收使用项目专用的 Linux Chrome for Testing，安装日志和本机运行记录放在被忽略的 `.strata/setup/`。

密钥由用户填写到已被 Git 忽略的 `key.property`，使用应用已经支持的 `OPENAI_API_KEY=` 格式。检查配置时只报告是否加载成功，日志不输出密钥。先验证本地研究，再单独验证真实模型；本地测试显式选择 local 后端。

## Related notes audit

现有 [决策笔记与校验](../../implemented/process/2026-11-28-agent-notes-workflow.md) 管理笔记结构及校验入口，与本次应用运行环境的决定无冲突，保留并引用。其余活跃状态没有同主题的环境决定。

## Alternatives considered

- **将全部虚拟环境直接建在 D 盘项目目录**：与现有开发指南最接近，路径直观。但大量依赖文件会位于跨系统挂载目录；使用 Linux 目录加固定入口可保持现有命令，同时使依赖文件留在 Linux 文件系统。
- **改造为原生 Windows 运行**：可以共用 Windows Python 工具。但需要同时改管道读取、文件锁、框架解释器路径与测试入口，超出用户已选定的 WSL2 路线。

## Consequences

- **收益**：沿用已有 WSL2 和项目命令，主环境、隔离框架及浏览器均可运行；个人密钥只放在被忽略的配置文件，完整本地测试和一次真实模型验证都有实际结果。
- **代价**：环境入口链接依赖本机 Linux 路径，换机需重建；大型依赖下载需要稳定网络。本机启动辅助脚本仅在进程级使用已有代理，没有调整全局网络。
- **重访条件**：项目改为原生 Windows 运行、WSL 目录迁移或代理端口变化时，需要核对入口链接及本机启动脚本。已安装版本记录为 docs/environments 下三份 wsl2 快照。

## Verification

- 三个环境均通过 pip check。完整 unittest 的 30 项全部通过，0 跳过，含 LangGraph、AutoGen、AgentScope、CAMEL 四个真实 SDK 用例；Git eval 为 4/4。
- Studio、Git、静态回放三类浏览器验收通过。发现的问题分别记录在 [训练等待](../testing/2026-11-28-training-browser-wait.md) 与 [检索响应顺序](../bug-fix/2026-11-28-latest-knowledge-search.md)，修复与回归同批落盘。
- 本机服务在 localhost:8765 后台运行，Windows 端 local 研究 completed，含 4 条引用；独立 A2A SDK 和官方 MCP probe 均通过。
- 用户填写 key.property 后仅检查加载布尔值。用户明确授权发送选中资料后，一次 1500 字符上下文的真实研究 completed，约 6.3 秒、1 条引用；未批量运行在线基准。
- 原始结果和本机启动辅助脚本保存在被忽略的 .strata/setup/；公开的环境、命令、范围与已知限制见 docs/ACCEPTANCE.md。本次验收复现长行截断，后续修复见[知识长行切片](../bug-fix/2026-11-28-lossless-long-line-chunks.md)。
