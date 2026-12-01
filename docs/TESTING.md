# 测试与结果判读

本页说明仓库中已经存在的验证入口、依赖和覆盖边界。环境安装见 [开发接手指南](DEVELOPMENT.md)，历史实测和本次核对结果见 [验收记录](ACCEPTANCE.md)。下列应用命令面向 macOS/Linux 或 WSL2，均从代码根目录执行。

## Python 与 Git 基线

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python strata.py eval
```

unittest 成功应以最终 `OK` 及跳过数量为准；`eval` 应显示四个案例通过并返回 0。`eval` 覆盖独立 Git 引擎，工作室的常规评测在“训练与评测”页面触发，两者用途不同。

| 文件 | 实际覆盖 |
| --- | --- |
| [test_agent.py](../tests/test_agent.py) | 固定 HEAD、回滚、第一父链、缺失与未知值、部分窗口、并发检查点；另有独立的目标解析、类型和 Ollama 响应校验 |
| [test_cli.py](../tests/test_cli.py) | 非演示仓库上的跨进程 ask → resume → report → verify |
| [test_studio.py](../tests/test_studio.py) | 本地六种模式、临时注册模式与整数工具、工作流校验、长连接 MCP 读回替换资料、上下文与引用、小镇记忆、研究恢复、终态事件可见时取消、A2A 映射写失败回滚及并发和重启重试 |
| [test_research_extras.py](../tests/test_research_extras.py) | GAIA 格式对齐与边界、低代码导出、ANP 登记发现、四个真实研究框架 |
| [test_repository_workspaces.py](../tests/test_repository_workspaces.py) | 认证 Git HTTP、完整历史、固定提交、PAT 替换和密钥丢失、更新失败保留、中断限时、跨仓库请求与协议隔离 |

只复验受影响的模块时，可使用以下单文件入口；具体修改与检查的对应关系见 [开发指南](DEVELOPMENT.md#4-开始修改与回归)。

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_studio.py' -v
.venv/bin/python -m unittest discover -s tests -p 'test_research_extras.py' -v
.venv/bin/python -m unittest discover -s tests -p 'test_repository_workspaces.py' -v
```

框架用例通过 `skipUnless` 检查依赖：LangGraph、AutoGen 检查主环境包，AgentScope、CAMEL 检查隔离解释器。`OK (skipped=…)` 表示这些路径没有执行。主依赖和两个隔离环境都齐备后，应分别看到四个框架用例为 `ok`；解释器存在但包损坏会实际失败。

测试使用临时 Git 仓库与状态目录，本地策略和模型替身不会验证真实 OpenAI 账户。原生 Windows 的 Git 读取会报 `WinError 10038`，Studio 测试导入会受 `fcntl` 限制；平台要求见 [配置参考](CONFIGURATION.md)。

终态回归从独立 SQLite 连接观察到完成事件后立即请求取消。A2A 回归分别拒绝映射写入和线程池投递，检查前者整笔回滚、后者可按同一 ID 恢复。MCP 回归让真实 stdio 客户端保持连接，在两次查询之间替换同标题资料，并读回替换前的历史报告。

## 浏览器验收

需要 Node.js 22+ 和可执行的 Chrome。脚本使用 Chrome DevTools 协议，默认在 macOS 查找系统 Chrome，在其他环境调用 `google-chrome`。自定义路径通过 `CHROME_BIN` 指定。

```sh
PYTHON="$PWD/.venv/bin/python" node tests/browser.mjs --studio
PYTHON="$PWD/.venv/bin/python" node tests/browser.mjs --repositories
PYTHON="$PWD/.venv/bin/python" node tests/browser.mjs
node tests/browser.mjs --replay
```

| 入口 | 启动方式与覆盖 |
| --- | --- |
| `--studio` | 启动临时 Studio；提问、按编号展开保存的原文、导出、刷新后追问、历史重开、任务 SSE、工作流、资料导入、离线旅行 MCP、小镇、评测、CPU 训练与权重预测、协议页和移动宽度 |
| `--repositories` | 启动合成 Git smart HTTP 与 Studio；添加两个认证仓库、分支拉取、单选切换、在途 SSE 隔离、导出与 Git 链接、返回历史及 390px 宽度 |
| 无参数 | 启动合成 Git 演示；证据选择、导出、暂停／单步／继续、歧义确认、历史、移动宽度及 JS 异常 |
| `--replay` | 用 `python3 -m http.server` 提供 `docs/`；核对三份记录的摘要、出处和完整结果，展开过程后逐步播放，并检查移动宽度 |
| `--replay URL` | 对指定的已部署静态页面运行同一套回放检查 |

任务运行中可展开 SSE 轨迹，结束后详情页读回已保存产物并显示导出操作。跨仓库导出用例等到下载链接实际出现，再核对其仓库前缀与任务 ID。

`PYTHON` 只覆盖 Git／Studio 子进程解释器，回放本地服务器仍从 PATH 调用 `python3`。Studio 默认使用 `.venv/bin/python`，Git 演示默认使用 `python3`。Chrome 和应用均使用临时目录，脚本退出时清理；选择 headless Linux Chrome 时还需满足该机器的 Chrome 运行条件。

普通页面检查默认等待 12 秒，CPU 训练完成使用独立的 90 秒上限，并继续校验检查点预测和注意力矩阵。知识页面导入长行并查询尾部词，同时受控延迟默认检索响应，确认最新查询的结果保留。旅行页面验证空值、小数和越界值提示对应字段且运行数不增加，并提交两组边界值及默认值完成离线行程。[长行切片](https://github.com/glimjoe/strata-agent-studio/issues/1) · [旅行表单](https://github.com/glimjoe/strata-agent-studio/issues/4)

协议中心浏览器检查暂停 MCP 响应，验证等待和超时提示，再用真实探测验证重试结果。`test_mcp_probe.py` 使用真实本地 HTTP 和 stdio，令合成子进程收到工具调用后保持阻塞并忽略 SIGTERM。以 1 秒截止验证连接保持时返回 HTTP 504、提前断连时也回收线程和进程，随后真实探测仍成功。[MCP 探测](https://github.com/glimjoe/strata-agent-studio/issues/5)

浏览器验收使用本地策略，不证明 OpenAI、Crossref 或实时旅行服务可用。额外给无参数命令传一个文件路径可以保存 Git 演示截图，这是该分支的独立可选参数。

## 协议与真实外部服务

先在另一终端启动完整 Studio，以下 `BASE` 替换为终端打印的地址。

```sh
BASE=http://127.0.0.1:8765
.venv/bin/python tests/protocol_client.py "$BASE"
```

独立 A2A 客户端需要额外安装开发指南中使用的 `a2a-sdk==0.3.26`。它通过独立 SDK 验证发现、message/send、完成状态、artifact 和 tasks/get；MCP probe、ANP 与低代码的复跑请求见 [接口手册](INTERFACES.md)。

| 额外验证 | 可观察的成功信号 |
| --- | --- |
| 真实 OpenAI 研究 | 选择 OpenAI ReAct，轨迹有原生工具调用、模型用量与有效来源，任务最终完成 |
| 学术检索 | 开启学术开关，工具结果有 Crossref 题录／DOI，报告能打开相应来源 |
| 实时旅行 | 选择实时来源，分别检查地理、天气、住宿输出及缺价说明 |
| BFCL 三题 | 三条固定样本各有期望、实际和匹配结果，保留样本 revision |
| 双向盲评 | 两份同题已完成报告，保留交换顺序后的两次投票与最终判定 |

这些步骤会访问第三方服务，OpenAI 路径会使用所配置账户。单次成功、三个 BFCL 样本或自建 GAIA 格式样例只覆盖各自的输入；记录成绩时附上实际范围、模型、环境和日期。

## 决策笔记与 CI

```sh
npm run verify-notes
git diff --check
```

笔记校验需要 Node.js 22.6+，无需 `npm install`，依次检查目录／链接、文件格式和归档封印。完整约定见 [笔记规则](../.agents/notes/AGENTS.md)。

[Verify Studio 工作流](../.github/workflows/verify.yml) 中的 `verify` 使用 Ubuntu、Python 3.13、Node.js 22，安装主依赖，执行全部 unittest、Git `eval`、Studio、仓库管理与 Git 浏览器验收。AgentScope/CAMEL 的隔离环境、独立 A2A SDK、真实 OpenAI、实时外部数据及静态回放不由这个任务自动覆盖。`verify-notes` 是独立任务，使用 PR 基线或 push 前提交检查归档只增不改。

## 发现问题与记录证据

第二轮新增恢复尝试和训练逐题对照的回归。`test_studio.py` 检查锁前取消、并发恢复及实际检查点复用；Studio 浏览器核对同 ID 恢复、重开持久边界、同题三阶段数值、错序与缺失结果，以及 390px 交互。验证来源和限制见 [第二轮独立验收](qa/round-002-acceptance.md)。

第三轮在 WSL2 的新源码副本和新虚拟环境中运行 `test_research_extras.py`，四个真实 SDK 均执行 local 研究，7 项通过且无跳过。进程中断验证在隔离状态中实跑训练 `SIGTERM` 和受控研究 `SIGKILL`，同时核对重启后任务身份、恢复方式和持久化结果。本轮定向检查没有新增自动回归，覆盖边界和复验方法见 [安装记录](qa/round-003-installation.md) 和 [恢复记录](qa/round-003-recovery.md)。新的验收者实际复跑依赖检查、本地研究和训练 `SIGKILL` 恢复，见 [独立验收](qa/round-003-acceptance.md)。

SDK 初次独立复跑受审批限制，后续在白名单环境、新 HOME、无外网命名空间及覆盖子进程的 strace 下获批补齐，原七项全部通过且无跳过。本项目 local 模式不调用模型分支，但 SDK tracing 可受环境影响；需要证明未外发时，分别核实项目分支、第三方配置、内核隔离与实际系统调用。方法与证据边界见[SDK 隔离复验](qa/round-003-sdk-followup.md)。

针对 MCP 等待可使用标准库诊断入口 `scripts/diagnose_mcp.py`，在独立合成工作区运行顺序及有界并发请求，校验完整工具结果、记录逐次错误／耗时并检查专属子进程。传入的 `--state` 须是 MCP 实际数据库目录；错误目录的空进程统计无证明力。命令、样本与边界见 [#5 补充排查](qa/mcp-issue-005-followup.md)，受控无响应与默认 20 秒截止的真实 HTTP／stdio 验收见 [独立验收](qa/mcp-issue-005-acceptance.md)。

先核实输入、环境、当前提交以及是否已有同题 issue。提交问题时保留最小复现、预期／实际、错误或结构化输出、受影响路径和建议验收条件。用合成资料代替个人数据库、真实密钥及私人对话。

`test_studio.py` 检查 1800／1801 字符边界、长短行混合、重复片段 ID 和尾部词检索，并使用合成 Git 提交验证行号及同一提交的旧索引升级。[长行回归](https://github.com/glimjoe/strata-agent-studio/issues/1)
