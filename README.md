# Strata Studio · 层迹智能体工作室

在一个本地工作区运行研究团队、编排有类型依赖的工作流、检索仓库证据，并训练一个小型工具策略。每次研究都能打开原文、查看模型用量、按事件回放工具调用。项目自身的 Git 历史是默认研究对象。

![Strata Studio 工作台实机截图](docs/studio.png)

**[直接体验三次真实运行回放](https://glimjoe.github.io/strata-agent-studio/)** · [GitHub 自动验收](https://github.com/glimjoe/strata-agent-studio/actions/workflows/verify.yml)

换电脑后，从[开发接手指南](docs/DEVELOPMENT.md)安装和验收。需要保留旧调查或训练权重时，先读[工作区迁移](docs/MIGRATION.md)。修改后端与协议可查[开发架构](docs/ARCHITECTURE.md)和[本机接口](docs/INTERFACES.md)。

日常操作见[工作室使用手册](docs/USER_GUIDE.md)，启动参数、后端与联网条件见[配置参考](docs/CONFIGURATION.md)，各类检查及覆盖边界见[测试指南](docs/TESTING.md)。

在[仓库管理](docs/REPOSITORIES.md)页连接公开 GitHub 或使用 PAT 的自建 GitLab，获取分支并将代码拉到部署目录 `repos/`。列表单选框切换独立任务空间，同一仓库的分支共享任务历史与资料。

## 启动

需要 Git、Python 3.11–3.13 和 curl。以下命令适用于 macOS 和 Linux。

~~~sh
git clone https://github.com/glimjoe/strata-agent-studio.git
cd strata-agent-studio
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-studio.txt
.venv/bin/python strata.py studio --open --port 0
~~~

Mac 可在克隆后双击 **启动演示.command**。命令会打印本机工作台地址。运行状态、索引和训练检查点保存在被 Git 忽略的 .strata 目录。Windows 可在 WSL2 中使用以上命令。

在提问框右下角点「模型 → 管理模型服务」，可接入 DeepSeek、ChatGPT 或自定义网关。填写服务的 Key，获取模型并勾选保存，即可在工作台选择模型和思考等级。DeepSeek Flash 默认使用 max，ChatGPT Terra 默认使用 high。也可直接选择本地检索。启动时通过 `OPENAI_API_KEY` 或 `key.property` 配置的 OpenAI 连接继续可用。[模型服务操作步骤](docs/MODEL_PROVIDERS.md)

LangGraph 和 AutoGen 随主环境安装。AgentScope 与 CAMEL 使用各自的解释器，以兼容各 SDK 的依赖；安装完成后刷新工作台，策略菜单会显示对应选项。

~~~sh
python3 scripts/framework_envs.py all
~~~

## 五分钟体验

1. 在工作台点“最近有哪些 Git 提交？”，再点“开始查找”。结果页点引用编号可读原文，点“继续追问”可询问其中一次提交的细节。
2. 展开“研究选项”，切换到多角色研究，按需勾选“联网检索学术来源”。在结果页展开“查看执行过程”可比较研究员的问题和工具返回的 DOI。
3. 从“更多工具”打开「工作流」，删除草稿到审稿节点的边并保存，观察类型检查结果。恢复依赖后运行整张图，在轨迹里逐节点核对输入与产物。
4. 在「旅行规划」生成两日行程，展开 MCP 握手与三次工具调用。到「赛博小镇」告诉居民一件事，再次对话查看召回记忆和好感度变化。
5. 在「训练与评测」启动 SFT → GRPO，检查训练前后同一留出集的得分，再加载此次生成的检查点进行预测，查看真实注意力矩阵。可以用三道固定的公开 BFCL 样本实测 Terra 的原生工具选择。

## 工作台

| 页面 | 可执行能力 |
| --- | --- |
| 仓库管理 | GitHub/GitLab 连接、分支列表、拉取与更新、PAT 替换、多个仓库的任务空间切换 |
| 工作台与最近任务 | 直接回答、ReAct、Plan-and-Solve、Reflection、多角色团队、工作流、LangGraph、AutoGen、AgentScope 和 CAMEL 驱动研究；Responses、Chat Completions 和 Messages 工具回传、来源校验、取消与检查点恢复、追问、报告导出 |
| 项目资料 | 索引提交快照，导入与更新文本；BM25、基于语料 SVD 的 LSA 和倒数排名融合；工作记忆及三类持久记忆 |
| 工作流 | 添加算子、连接依赖、保存和载入图、JSON 导入导出、拓扑和输入类型检查、沿边传递证据 |
| 旅行规划 | 一个 MCP 服务会话供景点、天气和住宿研究员使用；预算约束、地理近邻排程、来源和未知价格标记 |
| 赛博小镇 | 地图、时钟、居民行动、相遇、关系、对话、角色隔离的情景召回及跨重启持久化 |
| 训练与评测 | PyTorch 自回归小模型、监督微调、组内归一化奖励、裁剪策略更新和 KL 约束；Strata 评测、BFCL 样本、GAIA 格式本地评分、双向盲评 |
| 协议中心 | 官方 MCP 客户端与服务端；A2A v0.3 JSON-RPC 任务与产物；ANP 本地服务登记和 JSON-LD 发现；n8n 工作流及 OpenAPI 工具定义 |
| Git 调查台 | 第一父链、断点续跑、回滚检测、逐提交证据复核，[独立调查指南](docs/GIT_AGENT.md) |

## 架构

~~~mermaid
flowchart LR
  UI[工作台] --> HTTP[本机 HTTP 与 SSE]
  EXT[MCP / A2A / 低代码客户端] --> TOOLS[能力目录]
  HTTP --> JOB[持久化任务协调器]
  JOB --> R[研究循环与角色交接]
  JOB --> L[训练 / 评测 / 行程]
  R --> M[任务选定的模型与协议]
  R --> TOOLS
  L --> TOOLS
  TOOLS --> K[Git / 混合检索 / 记忆 / 公开数据]
  R --> DB[(SQLite WAL · 检查点与事件)]
  L --> DB
  DB --> HTTP
~~~

- **可复核的报告**。工具返回带稳定 ID 的证据块。写作与审稿只使用上下文预算内的资料。服务端检查正文引用与列表是否一致，以及 ID 是否存在；引用存在仍需读者判断来源是否支持每项陈述。
- **可恢复的外部调用**。已完成的工具与模型步骤会缓存可重放结果。中断后按任务 ID 恢复。一次远程请求已经计费且进程在本地落盘前退出时，该请求可能重做。
- **可区分的训练对象**。训练实验更新本地小型 Transformer，开放模型用于规划、工具选择或写作。训练集、留出集、奖励函数、逐题轨迹和权重文件都可以检查。
- **运行边界**。单用户回环服务，工作进程持有工作区独占租约，最多四个后台任务。旅行费用为估算，实时住房价格可能缺失。实时论文与城市信息依赖第三方公开服务。低代码远端运行器需要一个可达的服务地址。

[验收记录](docs/ACCEPTANCE.md) · [课程能力与实现边界](docs/CURRICULUM.md) · [面试演示与设计追问](INTERVIEW.md) · [课程原文](https://datawhalechina.github.io/hello-agents/)

## 验证

~~~sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python strata.py eval
node tests/browser.mjs --studio
node tests/browser.mjs --providers
node tests/browser.mjs --replay
node tests/browser.mjs
~~~

浏览器验收需要 Node.js 22+ 和 Chrome，可用 CHROME_BIN 指定路径。Studio 验收使用独立临时目录与本地策略；真实模型的评测由用户在工作台启动，费用计入用户配置的 OpenAI 项目。BFCL 运行时下载固定版本的公开样本，GAIA 的参考答案和预测仅在本机评分。

## 外部协议入口

启动 Studio 后，用终端打印的主机与端口替换 BASE。MCP 也可作为独立 stdio 服务使用。

~~~sh
.venv/bin/python -m strata.studio.mcp_server --repo . --state .strata/mcp
curl "$BASE/.well-known/agent-card.json"
curl "$BASE/.well-known/agent-descriptions"
curl -H 'Content-Type: application/json' -d '{"question":"解释 ReAct","backend":"local"}' "$BASE/integrations/research"
~~~

课程是设计参考，本项目使用独立实现和自建演示数据。外部 SDK、数据集和服务各自遵循其上游条款。
