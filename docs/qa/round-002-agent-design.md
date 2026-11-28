# Agent 技术设计评审（round-002）

结果：**ISSUES**（一个需求候选待审核；本角色未确认运行缺陷）。

## 运行信息

- 角色：Agent技术设计。
- 请求模型：`gpt-6-luna` / `high`。工具接受该请求参数，但没有返回服务端实际模型 ID；不能据此核实底层实际路由。
- 基线：`5b48fcd773c46979dd3ec14a5c2cc4509e997d39`，分支 `codex/pstack-round-002`。
- 实例：仅使用 `agent_design` 隔离实例 `http://127.0.0.1:45503`，backend 为 local；无密钥、无个人资料、无学术检索或实时服务。
- 用户文档先行：检查了 [工作室使用手册](../USER_GUIDE.md) 的研究/策略/运行/评测章节、[开发接手指南](../DEVELOPMENT.md)、[开发架构](../ARCHITECTURE.md) 和 [本机接口](../INTERFACES.md)，再操作 UI、读实现。

## 操作与实际结果

在研究台以相同合成问题运行 ReAct 和 Plan-and-Solve：

> 在这个项目的研究 Agent 中，检索、工具调用、上下文和来源如何衔接？请用本地仓库证据说明，并指出停止条件。

两次请求均固定在基线 HEAD，`backend=local`、`web=false`、`budget=8500`，状态均为 `completed`。

1. ReAct 运行 `affd8ab874bd4df7aa1c3dfbcd798d11`：轨迹是 `run.started` → `search_sources` 工具调用/结果 → `commit_history` 工具调用/结果 → `context.packed` → `draft.created` → `run.completed`。来源、引文、报告导出均可读。
2. Plan 运行 `ddceeefd4cf3427cbf2025f2a4174ce2`：`plan.created` 生成原问题及“实现与证据”“边界与验证”三个任务；三名研究员分别检索并向撰稿人交接来源；随后 `context.packed`、`draft.created`、`run.completed`。详情页可展开每条事件，报告列出所引用来源，可导出 Markdown。

两次运行证明 local 路径能展示已发生的控制流和来源，不能用于推断模型质量或模型自主决策。Plan 运行发生在 ReAct 运行之后，前一运行已写入情景记忆；Plan 的 `context.packed` 包含一条 memory ID。因此两次运行上下文并不完全相同，不构成受控质量比较。

UI 与代码边界核对：

- `Research.execute` 将策略分到内建研究、图工作流或框架适配器。
- `Research.collect` 的模型自适应工具循环仅在 `backend=openai` 时启用。local ReAct 是规则检索，遇到仓库/提交词时另调 `commit_history`；local Plan 固定三个任务并行收集。local 写作按排序摘录来源，不调用模型。
- `Research.pack` 记录打包来源 ID、记忆 ID 和字符预算；工具结果事件给出来源标题与定位。完成页提供引用来源、导出和继续追问。
- LangGraph/AutoGen 在主解释器中运行固定编排；AgentScope/CAMEL 由隔离 worker 发出角色操作，主进程持有工具/模型调用。手册的高层描述与这些边界一致，但具体交接及停止条件需追踪不同实现。
- 单次初始 harness 检查曾使用不存在的 `/runs` 列表路由，得到 HTTP 404；同一脚本还用页面文本的宽泛匹配过早判定运行完成。保留了当时 `react-result` 快照，未将其视为产品缺陷；改用手册支持的 `/runs/{id}` 读回并等待实际完成后，取得了上面的有效 UI/事件证据。

## 需求候选

1. **#6：为研究策略补充按后端区分的执行与停止条件说明** — [GitHub Issue](https://github.com/glimjoe/strata-agent-studio/issues/6)，状态为需求候选待审核，与 [本轮总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3) 关联。

   现状与困难：手册策略表介绍了各模式的大致用途，架构说明给出 OpenAI ReAct 时序图并用简短说明概括 local 路径。实际运行表明，同为 ReAct 的 local 与 OpenAI 在决策方法不同；Plan、Reflection、Team 及四种框架的输入、交接、分支和成功停止条件也不同。现有轨迹可以复核已发生事件，代码也能给出答案，但读者需要逐条追踪多个模块，且轨迹无法解释未触发分支。

   已有替代方案与代价：运行每种模式、展开事件、导出报告并阅读 `research.py`、`frameworks.py`、`bridge.py`。双向盲评可评审同题报告，但它本身会调用模型，不说明策略控制流。替代方案适合核实单次运行，阅读成本较高，也要求读者从实例反推停止规则。

   最小范围：仅在用户手册或架构说明增加当前策略的“模式 × 后端”执行说明，列出输入、决策、输出/交接、正常停止或分支，并注明模型调用边界；不改应用代码、轨迹格式或策略数量。

   可观察 AC：覆盖当前所有研究模式；在 local/OpenAI 差异处明确分列；每种模式有可与完成任务事件对应的交接/终止说明；逐项对照 `research.py`、`frameworks.py`、`bridge.py`；明确 local 路径只验证确定性流程，不作为模型质量证据。

   不应实现条件：若审核认为现有文档足以让读者判断后端差异、交接与停止条件，或代码近期统一执行边界使表格很快失效，则不采纳，也不为文档需求调整运行逻辑。

未发现或未提出的候选：没有把单次 local 输出差异解释成性能/质量改进；没有建议增加 Agent、框架或比较机制。Issue 搜索了 agent mode、local research、trace/context 等关键词，未找到重复项；已知 #1–#5 中 #3 是本轮总跟踪，其余主题不重叠。

## 原始收据与覆盖缺口

- 运行详情、23/8 条原始事件、最终报告和 Markdown 导出：`.strata/qa/round-002/agent_design/agent-design-receipts.json`。
- UI：`initial.{png,txt}`、`react-run-loaded.{png,txt}`、`plan-form.{png,txt}`、`plan-run.{png,txt}`；截图各有同名 `-errors.json`。`react-result` 是上述已记录的 harness 过早判定快照，不代表最终状态。
- 体验脚本：`.strata/qa/round-002/agent_design/exercise.mjs`；运行入口为项目 harness `harness.mjs`。
- 未覆盖 OpenAI 实际模型、Reflection、Team、workflow、LangGraph、AutoGen、AgentScope、CAMEL 的运行；没有尝试取消或恢复。local 运行不提供真实 SDK 或模型行为验收。
- 本角色未修改应用、测试、配置、用户文档或决策笔记；未运行测试。报告为唯一应提交的本角色稳定记录。
