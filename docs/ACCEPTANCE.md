# 可复验的交付证据

下表保留原交付环境中的实测结果。旅行规划和赛博小镇的交互步骤仅适用于旧版本，当前版本保留[静态回放](https://glimjoe.github.io/strata-agent-studio/)与旧数据。各入口的依赖和覆盖边界见 [测试指南](TESTING.md)，本次源码与文档核对结果记录在文末。

| 项目 | 已观察到的结果 | 复跑位置 |
| --- | --- | --- |
| OpenAI | 官方模型列表包含 gpt-6.1-terra，真实 Responses 会话以 high 强度返回原生函数调用，工具结果回传后生成带引文报告 | 本机研究台，选择 ReAct 与 Terra |
| 自仓库调查 | trace_target 检出版本字段由不存在变为存在，首次出现于 b1ef1b75；打开旧版 Git 证据接口也返回同一提交 | [原始提交](https://github.com/glimjoe/strata-agent-studio/commit/b1ef1b75dbb81e6a344ab9716ce7536c9ae29980) 与公开回放 |
| 实际训练 | 固定 seed 17 的一次 Mac CPU 运行中，同一留出集依次命中 0/24、14/24、16/24。重新加载本地权重能产生两步动作 | 训练与评测 → 运行 SFT → GRPO；代码见 training.py |
| BFCL | Terra 在固定版本的 simple_python_0 至 simple_python_2 上通过本项目的函数名/参数匹配 3/3 | 训练与评测 → 实测 BFCL 三题。这是样本结果，完整官方排行榜未执行 |
| 旅行 | 成都实时样例共取得 30 个带坐标地点、天气预报和 4 个住宿候选，按约束选出当日 3 个地点。外部数据会变化 | 旅行规划选择实时来源，城市填 Chengdu |
| 协议 | 一个官方 MCP 客户端完成 initialize、list_tools 与三次旅行工具调用；独立 A2A Python SDK 能从 Agent Card 发现端点，解析 task、artifact 并按 ID 再查询 | 协议中心；额外安装 a2a-sdk 0.3.x 后可运行 tests/protocol_client.py 加本机地址 |
| 独立 SDK | LangGraph 条件图、AutoGen 轮转消息、AgentScope 消息广播、CAMEL 双角色分别在真实 SDK 上运行 | tests/test_research_extras.py；后两者使用 scripts/framework_envs.py 安装独立环境 |
| 恢复与盲评 | AgentScope 的一次真实 Terra 研究遇到 TLS 错误，从同一任务恢复后完成。对该报告与 CAMEL 的同题报告交换 A/B 顺序，两次 Terra 评审选择同一份 | 研究记录的恢复按钮、训练与评测中的双向盲评 |
| 浏览器 | 真实 Chrome 操作研究、SSE、工作流执行、资料导入、旅行 MCP、居民对话、评测、训练权重预测、协议中心和移动宽度 | node tests/browser.mjs --studio |
| 公开页面 | 浏览器只读取公开的精选样例 JSON。运行中的模型、SQLite 和私钥留在用户机器上 | [GitHub Pages](https://glimjoe.github.io/strata-agent-studio/) |

GAIA 提供评分格式兼容性，仅用自建输入验证了数字、列表和文本归一化，未分发或评测受限官方题集。低代码导出提供工作流与工具定义，当前验收覆盖本机 HTTP 连接；上线具体 Dify、Coze 或 n8n 实例需要该实例的网络可达性和权限。

## 2026-11-28 源码与文档核对

核对基线为 `c4c76bd1f8372190e6893c868ba42e4ffe1e3e0c`，运行环境为原生 Windows、Python 3.11.15、Node.js 24.12.0。此次补充使用手册、配置参考和测试指南，参数和行为对照 CLI、任务协调器、前端、索引器及现有测试。

- `strata.py --help` 与 `studio --help` 可执行，启动参数与新增配置表一致。
- `test_agent.py` 的 4 项独立 ProbeTest 通过；其余 11 项在创建 Repository 时因 Windows selector 的管道限制报 `WinError 10038`。`test_cli.py` 与 Git `eval` 同样受此限制，未取得完整通过结果。
- 随后在本机已有的 WSL2／Ubuntu 24.04 中补跑 Git `eval`，Python 3.12.3 下四个案例全部通过。WSL 已有 Git、curl、Node.js 24.19.0 和虚拟环境支持，PyPI 请求返回 HTTP 200；其当前 Python 尚未安装项目主依赖，也未读取到 OpenAI 环境变量。
- 用真实 Knowledge、Database 和临时 SQLite 复现：1816 字符单行输入只保存 1800 字符；换行后尾部标记保留。问题提交为 [issue #1](https://github.com/glimjoe/strata-agent-studio/issues/1)。
- 新增与更新文档中的 61 个本地链接及锚点检查通过，最小工作流 JSON 通过实际图校验器，GAIA JSONL 字段通过实际评分器。`npm run verify-notes` 的三项校验与 `git diff --check` 通过。

上述初始文档核对没有重跑完整 Studio、浏览器或真实模型验收；后续 WSL2 验证记录如下，文首的既有成绩保持原交付证据的范围。

## 2026-11-28 WSL2 运行与完整本地验收

本机使用现有 Ubuntu 24.04／WSL2、Python 3.12.3、Node.js 24.19.0、Chrome for Testing 158.0.8127.88。主环境为 CPU PyTorch 2.15.0+cpu、NumPy 2.5.5、MCP 1.30.0、LangGraph 1.2.24、AutoGen 0.7.4；隔离环境分别安装 AgentScope 1.0.10、CAMEL 0.2.90，独立 A2A 客户端为 0.3.26。

| 验证 | 本次结果 |
| --- | --- |
| 三个环境 `pip check` | 均无依赖冲突；版本快照位于 [environments](environments/) 的三份 wsl2 文件 |
| 完整 unittest | 30 项通过、0 跳过，四个真实框架用例均执行；实际用时约 27.5 秒 |
| Git `eval` | 4/4 案例通过 |
| Studio 浏览器 | 通过研究、事件、工作流、知识、旅行 MCP、小镇、评测、检查点预测、协议及移动宽度检查，约 29.1 秒 |
| Git 浏览器／静态回放 | 两类均通过，分别约 6.2 秒、3.4 秒 |
| 独立 A2A SDK | 发现、研究任务、artifact 和按 ID 回读通过；SDK 提示旧 A2AClient 接口将来弃用 |
| MCP probe | 完成初始化并发现 6 个工具及 strata://workspace，commit_history 调用通过 |
| 持续运行的本地服务 | Windows 端通过 localhost:8765 完成 local 研究，返回 completed 和 4 条引用 |
| 真实模型小范围验证 | 经用户明确授权后，使用配置文件完成一次 simple 研究；约 6.3 秒，1 条引用，用量 input 856／output 141 |
| 实际 CPU 训练 | 本地 API 训练完成，约 14.8 秒；同一 24 项留出集依次命中 0、14、16 项 |

排查并修正两处验收问题：训练首次运行超过通用的 12 秒等待，只将训练步骤上限改为 90 秒；知识检索旧响应可覆盖新结果，使用请求序号只接受最新响应。后者的受控响应顺序场景在修复前失败、修复后通过，跟踪于 [issue #2](https://github.com/glimjoe/strata-agent-studio/issues/2)。修复和回归测试目前保留在本地工作区。

本机代码位于 `D:\knowledgeBase\strada`，WSL 路径为 `/mnt/d/knowledgeBase/strada`。环境文件在 `~/.local/share/strata/strada-wsl-envs/`，项目的 `.venv`、`.strata-envs` 为入口链接。个人配置为被 Git 忽略的 `key.property`，采用 `OPENAI_API_KEY=` 格式；只核对加载状态，不记录密钥。

服务后台保持运行于 `http://localhost:8765`。本机启动辅助脚本、PID、日志与各项原始测试输出位于被忽略的 `.strata/setup/`。需要重新启动且原进程已结束时，可在 PowerShell 执行：

```powershell
wsl -d Ubuntu-24.04 -- python3 /mnt/d/knowledgeBase/strada/.strata/setup/start-studio.py
```

该辅助脚本属于本机运行材料。它在进程环境中使用已验证的宿主机代理，并绕过 localhost；没有更改全局代理或防火墙。换机需重建 Linux 环境，不能把入口链接当作环境备份。

本次没有批量运行在线 BFCL、双向模型盲评或重新验收实时旅行／学术数据。上述检查覆盖已列出的路径，远端 CI 尚未运行。长行截断在本次 WSL2 验收中复现，后续修复和回归见[第一轮实现记录](qa/round-001-implementation.md)。

## 2026-11-28 pstack 第一轮用户体验与独立验收

在 `codex/pstack-round-001` 完成五个 Luna 模拟用户、Terra 审核、Sol 实现和新的 Terra 独立验收。体验基线 `9c7c564`，修复提交 `4ef4947f48874bbda199ededb9aef8a6c4e15cf0`。角色均显式请求指定模型和 high；工具接受参数，未返回底层服务端模型标识。配置、完整交接和证据见 [第一轮总报告](qa/round-001.md) 与 [独立验收](qa/round-001-acceptance.md)。

原有 [#1](https://github.com/glimjoe/strata-agent-studio/issues/1) 长行截断及新发现 [#4](https://github.com/glimjoe/strata-agent-studio/issues/4) 旅行范围校验已在本地修复并独立 PASS。新发现 [#5](https://github.com/glimjoe/strata-agent-studio/issues/5) 保持待补证据：原体验一次 10 秒无结果，独立审核和验收各一次成功，未实施推测性修复。

在修复提交上完整复跑：unittest 32 项、0 跳过，四个真实 SDK 执行；Git eval 4/4；Studio、Git、静态回放三类浏览器、独立 A2A、本地 MCP、三个环境 pip check、笔记与差异检查全部通过。本次所有产品操作使用隔离状态、合成资料和 local 策略，未使用个人配置或在线模型。旧上传资料需同标题重新导入原文；Git 旧格式索引在新版服务启动时重建。

本轮结束后关闭专属 QA 服务并保留本地证据。日常 8765 服务未重启，其后端仍需重启后加载本轮修复。所有提交仍在本地分支，远端 CI、推送、合并与发布没有执行。

## 2026-11-28 MCP 补充排查与日常服务更新

用户随后授权重启日常服务并继续 #5。正常隔离实验累计 131 次 HTTP、24 次真实 UI 均成功，没有确认原自然长等待的根因；原快照实际上包含最终成功结果，已更正证据描述。受控无响应暴露探测无整体截止，修复提交 `366212ca0403a1d7e3793f0f9b2c5857a83f2fb1` 增加 20 秒截止、SDK 资源清理、HTTP 504 与页面等待及重试反馈。

独立验收保留生产默认 20 秒、让子进程自限 60 秒且忽略 SIGTERM，24.023 秒收到 504，实际 PID 和请求线程已退出，正常重试成功。完整 unittest 33 项、0 跳过，四个真实 SDK 执行；Git eval 4/4、三类浏览器、A2A、MCP、三环境依赖与笔记检查全部通过。日常服务已重启加载修复，索引格式 3，配置加载正常，Windows 端另一次真实 MCP 返回 200 和有效 Git 结果；专属实验服务已关闭。

本次仍未推送或合并。详情见 [补充排查](qa/mcp-issue-005-followup.md)、[独立验收](qa/mcp-issue-005-acceptance.md)；流程评价建议保留工程闭环，完整五场景用于发布及较大改动，日常使用定向验证，见 [流程评价](qa/pstack-workflow-assessment.md)。

## 2026-11-28 第二轮工程需求交付

五个独立工程视角提出四项候选，Terra 收窄采纳 #6 文档、#8 恢复尝试边界和 #9 训练阶段逐题对照；#7 归为呈现增强并延后。Sol 实现提交 `67ef3abaec81e1c6b9b20b497c8ff7abd60c543d` 经新的 Terra 独立验收，三项均 PASS。详情见 [第二轮总报告](qa/round-002.md)、[独立验收](qa/round-002-acceptance.md)。

完整 unittest 35 项、0 跳过，四个真实 SDK 执行；Git eval 4/4，Studio 浏览器复跑、Git／回放浏览器、A2A、MCP、三环境依赖及笔记检查最终通过。首次 Studio 在 12 秒内未收到服务地址，原因未确定；不能归因于 export 回车，原始失败与通过复跑分别保留。独立操作与受控回归验证恢复顺序、并发和锁前取消、三阶段同题匹配、旧结果缺失和移动交互。

专属实例已关闭，日常服务已重启加载已验收版本，配置和索引状态正常。只使用 local 与合成资料，未验证在线模型、实时旅行、自然崩溃恢复或干净机安装。所有改动有工程文档与必要决策记录，尚未推送或合并。

## 2026-11-28 第三轮安装与中断恢复

在冻结提交 `cb359947d1af950d006e018e54615a33b47f0f0a` 上，安装与中断恢复两项定向验证通过。已有 WSL2 和 pip 缓存用于安装，源码副本和三个虚拟环境均为新建。三套 `pip check` 通过，四个真实 SDK 的扩展测试共 7 项通过且无跳过。首次 local 研究完成并返回四条引文。AgentScope 通过项目安装器安装，CAMEL 按依赖声明和 WSL 快照手工安装后链接。见 [安装记录](qa/round-003-installation.md)。

真实 CPU 训练经 `SIGTERM`、重启和人工恢复后，从头训练完成，产出的权重可用于预测。受控 `SIGKILL` 后的 local 研究复用了已落盘的 `search_sources` 检查点，并执行了中断前尚未完成的 `commit_history`。两项均保留原任务 ID、输入和固定 HEAD，10 个本轮 SQLite 数据库的完整性检查通过。审核者在独立状态复跑了训练中断。测试范围限于记录的安装和中断路径，未覆盖全新操作系统、浏览器、全量套件及在线模型。见 [恢复记录](qa/round-003-recovery.md)、[必要性审核](qa/round-003-triage.md) 和 [第三轮总报告](qa/round-003.md)。

新的独立验收者检出文档交付提交 `522dbd4d53caeb07861b6b6e13b0972a20aa5793`，实际通过三套依赖检查、本地研究及训练 `SIGKILL` 后的恢复和预测。SDK 初次独立复跑被自动审批拒绝，原记录保留于[第三轮独立验收](qa/round-003-acceptance.md)。后续经源码审计、隔离网络与追踪器负对照，再以新受限命令正常申请审批，七项全部通过、无跳过，原测试未修改，本次没有观察到外发。见[SDK 隔离复验](qa/round-003-sdk-followup.md)。应用、测试、脚本和依赖没有变更。

## 2026-12-14 项目调查第一阶段

基于 `eb9a87a` 的本地改动，关联 [Git 历史展示 #7](https://github.com/glimjoe/strata-agent-studio/issues/7) 和 [工作台 #16](https://github.com/glimjoe/strata-agent-studio/issues/16)。本轮使用临时状态、合成 Git、当前项目已提交历史和本机模拟模型，未访问个人工作区或使用付费模型。

- [研究回归](../tests/test_studio.py)核对最新提交的 SHA、时间和标题进入模型工具回传与写作上下文，文末回答按原始偏移高亮。用合成仓库载入更新后的手册，询问 GAIA 缺失预测及多余 ID 的处理，首条命中手册原句。最近一次提交只添加一份文档时，追问仅返回该路径。
- [工作台回归](../tests/studio-browser.mjs)从最近提交追问文档变更，新增 81 条任务后翻页重开原报告。已停用的两项演示不再出现在导航中。[协议回归](../tests/test_repository_workspaces.py)验证旧路由不可用、研究接口保留。旧行程模拟数据重启后可读、可导出，未完成行程不能恢复。静态样例不变。
- Python 57 项通过，无跳过。Git eval 4/4。Chrome 工作台、模型服务、双仓库、静态回放及 Git 调查台通过。独立 A2A SDK 研究调用与一次 MCP 诊断通过。笔记校验通过。

本地追问使用词面匹配和固定版本，无法保证所有指代准确。文档清单范围见[接口手册](INTERFACES.md)。旧数据保留方式见[迁移说明](MIGRATION.md)。本轮未运行真实模型和生产环境升级。

## 2026-12-14 项目调查第二阶段

在第一阶段 `a8b6cfd` 基础上加入[版本影响分析](GIT_AGENT.md#版本影响分析)。使用本仓库 `5c31af4 → a8b6cfd` 核对，43 个路径与 `git diff --name-status --no-renames` 逐一相符，新增 2、修改 38、删除 3，每项都关联到目标提交。另用临时合成仓库检查合并、分叉、回滚、旧调用、配置、SQL、敏感路径过滤和分析上限。

Python 61 项通过，无跳过，Git eval 4/4。Chrome 的独立 Git、托管双仓库及 Studio 三组回归通过，覆盖从目标仓库进入、按目录筛选、两端原文、导出和 390px 宽度。决策笔记校验通过。回归建议及同名调用属于静态推断，本轮没有执行被分析项目的业务测试或外部模型推理。
