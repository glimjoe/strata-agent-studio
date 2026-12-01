# 开发架构与修改入口

以研究台的一次提问为例：浏览器地址先确定仓库任务空间，服务把问题、策略、仓库与分支身份和固定 Git HEAD 写入该仓库的 SQLite。工作线程执行模型或本地策略，工具返回可以复核的来源。浏览器用事件流显示进度，最后按原任务 ID 读取报告或继续追问。下面的文件均可从仓库直接打开。

## 从点击按钮到报告

| 顺序 | 实际代码 | 关键行为 |
| --- | --- | --- |
| 启动 | [CLI](../strata/cli.py)、[HTTP 服务](../strata/server.py) | 解析全局状态目录和目标仓库；绑定回环地址；校验 Host、Origin、POST 的内容类型与大小；提供静态文件 |
| 页面 | [工作台 HTML](../strata/studio/web/index.html)、[JS](../strata/studio/web/studio.js)、[CSS](../strata/studio/web/studio.css) | 浏览器按 hash 导航；读取 overview，提交 JSON，订阅事件，渲染报告和来源。独立 Git 调查前端在 [strata/static](../strata/static/) |
| 分派 | [Studio HTTP](../strata/studio/http.py)、[Service](../strata/studio/service.py) | `POST /studio/api/runs` 调用 `Service.submit`。验证输入、补充固定 HEAD、父任务摘要及图定义，写入 queued 后交给线程池 |
| 执行 | [Research](../strata/studio/research.py)、[编排器](../strata/studio/workflow.py) | 按模式计划、检索、调用工具、写作、审稿；把角色交接和来源写入事件。同一研究的工具、模型和部分节点可命中持久化检查点 |
| 模型和工具 | [Responses 适配器](../strata/studio/model.py)、[工具目录](../strata/studio/tools.py)、[检索与上下文](../strata/studio/knowledge.py) | 模型提出函数名及参数，Registry 再校验本轮允许的工具和参数。适配器回传函数结果，处理结构化输出与用量；写作阶段校验引文 ID |
| 输出 | [数据库](../strata/studio/db.py)、[HTTP 与 SSE](../strata/studio/http.py) | 以任务 ID 读取状态、结果、事件和 Markdown。任务完成后保存情景记忆；同一前端能按原 ID 读取历史 |

```mermaid
sequenceDiagram
    participant UI as 工作台
    participant S as Service
    participant D as SQLite
    participant R as Research
    participant M as 模型
    participant T as Registry / Git / 知识库
    UI->>S: POST runs
    S->>D: 固定 HEAD 并保存 queued
    S-->>UI: 202 和任务 ID
    S->>R: work
    loop 工具决策与观察
        R->>M: 指令和已选上下文
        M-->>R: 函数调用
        R->>T: 校验参数并执行
        T-->>R: 带 ID 的证据
        R->>D: 事件和检查点
        D-->>UI: 经 HTTP SSE 回放
    end
    R->>D: 写入报告和终态
    UI->>S: 按任务 ID 读取产物
```

流程图展示 OpenAI ReAct。选择本地策略时，研究、工具、来源和事件仍通过相同的应用入口，模型选择由本地逻辑完成。研究框架可调用的角色操作也回到同一套研究实现。

## 能力归属

| 改什么 | 先读哪里 | 耦合与复验点 |
| --- | --- | --- |
| 仓库目录、分支拉取与空间选择 | [工作区管理](../strata/studio/workspaces.py)、[Git 子进程](../strata/studio/git_process.py)、[仓库凭据](../strata/studio/repository_credentials.py) | 目录发布记录、固定对象库、分代工作树、Service 租约和显式请求作用域；核对中断、跨仓库 ID、PAT 脱敏与旧 CLI |
| Git 证据、回滚检测 | [旧引擎](../strata/engine.py)、[Git 对象读取](../strata/repository.py)、[观察规则](../strata/probes.py)、[报告](../strata/report.py) | `trace_target` 和独立 CLI 都使用这套引擎。核对第一父链、来源 SHA、文件缺失与数据类型；详见 [Git 调查指南](GIT_AGENT.md)与[证据基线](../.agents/notes/implemented/architecture/2026-12-01-git-evidence-engine.md) |
| 检索/记忆 | [knowledge.py](../strata/studio/knowledge.py)、[tools.py](../strata/studio/tools.py)、[research.py](../strata/studio/research.py) | Git 资料按提交分区；用户同标题资料重新导入会替换旧切片。BM25 和语料 SVD 结果按倒数排名融合；上下文预算同时留给证据与记忆。[资料与记忆基线](../.agents/notes/implemented/architecture/2026-12-01-knowledge-and-memory.md) |
| 研究模式、图编排 | [模式表](../strata/studio/modes.py)、[共享研究步骤](../strata/studio/research.py)、[图校验](../strata/studio/workflow.py) | 模式表提供名称、执行函数和菜单可用条件。工作流校验节点、重复边、环、输入类型和唯一输出，再由研究器沿边传递结果。[研究执行基线](../.agents/notes/implemented/architecture/2026-12-01-studio-research-runtime.md) |
| 第三方多智能体框架 | [frameworks.py](../strata/studio/frameworks.py)、[bridge.py](../strata/studio/bridge.py)、[worker.py](../strata/studio/worker.py) | LangGraph、AutoGen 在主解释器。AgentScope、CAMEL 由隔离子进程发出角色操作，主进程持有工具与模型；涉及环境的修改也要检查 [安装器](../scripts/framework_envs.py)。[框架与恢复边界](../.agents/notes/implemented/architecture/2026-12-01-studio-research-runtime.md#framework-and-recovery-boundaries) |
| MCP / A2A / ANP / 低代码 | [MCP 服务](../strata/studio/mcp_server.py)、[MCP 客户端](../strata/studio/mcp_client.py)、[协议](../strata/studio/protocols.py)、[集成定义](../strata/studio/integrations.py) | A2A 与 Studio HTTP 共享任务，MCP 为 stdio 子进程。交换参数或返回字段时同时更新客户端、样例与[接口手册](INTERFACES.md)。[协议基线](../.agents/notes/implemented/architecture/2026-12-01-local-protocol-boundaries.md) |
| 旅行、小镇 | [travel.py](../strata/studio/travel.py)、[town.py](../strata/studio/town.py) | 旅行一次会话调用地点、天气、住宿工具；小镇把居民、关系和时钟持久化，居民记忆以独立 scope 召回。离线和实时来源分别验证。[旅行基线](../.agents/notes/implemented/feature/2026-12-01-travel-mcp-planning.md) · [小镇基线](../.agents/notes/implemented/feature/2026-12-01-town-state-and-memory.md) |
| 训练、评测 | [training.py](../strata/studio/training.py)、[evaluation.py](../strata/studio/evaluation.py)、[benchmarks.py](../strata/studio/benchmarks.py) | 核对固定种子、两步动作、同一留出集、检查点预测和注意力数值。BFCL 样本、GAIA 格式评分和双向盲评有各自的输入与结果。[训练与评测基线](../.agents/notes/implemented/feature/2026-12-01-training-and-evaluation.md) |
| GitHub Pages | [静态入口](index.html)、[回放渲染](replay.js)、[样例](replays.json)、[导出器](../scripts/export_replays.py) | Pages 从静态 JSON 绘制回放，无本机 API。先跑 `node tests/browser.mjs --replay`，再核对公开部署 |

## 持久化与并发语义

一个被调查仓库对应一个 Studio 工作区。`Workspaces` 管理共享目录并按仓库缓存 Service，每个 Service 永久绑定自己的数据库、资料、记忆、权重目录和租约。启动本地仓库保留原路径哈希目录，受管仓库使用稳定 ID 目录；同仓分支共享此目录。每个 Service 的任务线程池最多同时运行四项任务；各仓库的训练与权重预测共用进程内同一把锁，以免并发创建模型干扰随机状态。任务事件按 `(run_id, seq)` 编号。浏览器断开只会中止订阅，后台任务仍由原 Service 管理。

HTTP 在入口解析 `/w/<仓库ID>/`，将固定 Service 交给 Studio、旧 Git API、SSE 或协议处理器。无前缀路由始终使用启动仓库；未知显式 ID 不回退。前端单选切换进行整页导航，所有请求、下载、EventSource 与 Git 链接使用该页面的固定前缀，其他标签页不跟随变化。

目录库只存配置、凭据密文和拉取操作/发布元数据，执行数据不合并迁移。受管仓库在固定裸对象库保留历史，新代码先检出到独立工作树；验证完成后原子发布分支/SHA/工作树记录。任务提交在同一仓库的发布锁下取得快照，索引与保存的任务使用该 SHA。已发布 SHA 的保活引用支持旧任务恢复和 CLI 复核；旧工作树清理不能覆盖外部修改。凭据与更新的操作边界见[仓库管理](REPOSITORIES.md)。

| 集合 | 数据 | 修改时应保护的行为 |
| --- | --- | --- |
| `studio_runs` | 类型、状态、固定输入问题、HEAD、结果、错误 | `queued → running → completed/failed`；取消经历 `cancelling → cancelled`。服务重启将仍在处理的项标为 `interrupted` |
| `studio_events` | 角色、动作、数据和顺序号 | 续订时能从上次 seq 继续读；界面上的成功以任务最终状态与产物为准 |
| `studio_objects` | 图、索引元数据、检查点、小镇状态、协议登记等 | 以 `(kind,id)` 隔离用途。研究检查点的 key 包含原任务 ID 和输入摘要，恢复必须沿用同一任务 ID |
| `documents`、`memories` | 原文切片及来源；带 scope 的情景、语义、程序记忆 | 已完成结果内嵌所用来源，更新知识库后旧结果仍可阅读。调整检索时校验当前 HEAD 与居民/工作区边界 |
| `runs`、`events` | 独立 Git 调查的状态、检查点版本和证据事件 | 通过期望版本做条件更新；状态和对应事件在同一事务落盘。这套乐观并发机制属于 Git 调查路径 |
| `policies/<id>.pt` | 训练完成后的模型权重 | 临时文件写完后替换。数据库的训练报告与磁盘权重使用同一任务 ID |

Studio 的研究步骤缓存与任务终态分别落盘。恢复请求以条件更新把任务置为 `queued`。执行线程认领该任务时，在同一事务中更新为 `running` 并追加 `run.resumed`。训练在获得训练锁后才认领。恢复后的研究重新进入执行逻辑，按输入匹配已完成步骤，只在命中时追加 `checkpoint.replay`。外部模型已经成功、缓存写入前进程退出时，恢复可能重复请求。训练、旅行和评测从其任务入口重新执行。[本机接口](INTERFACES.md#studio-http-速查)

变更表结构时检查已有 SQLite 文件的升级路径。建表发生在 [Store](../strata/store.py) 与 [Database](../strata/studio/db.py) 初始化处。目前没有独立的 schema 迁移版本管理器。[异路径迁移与读回验证](MIGRATION.md)

工作线程收尾时，`Database.finish_run` 在一次写事务内判定取消是否已受理，保存终态、结果或错误，并追加对应事件。A2A 提交在创建任务的事务中写入原有 `a2a-message` 映射，提交成功后才投递线程池。两处均沿用原任务 ID 和数据库布局。

## 新增模型服务

兼容 Responses、Chat Completions 或 Messages 的服务从工作台添加即可。若要为这种服务提供内置预设，在模型目录中登记默认地址、允许的接口格式和首选模型。遇到新的消息协议时，再补一个适配器处理请求、工具结果续接和响应解析，并用隔离端点跑通一轮带引文的研究。研究模式与工具继续使用同一执行路径。[模型目录](../strata/studio/providers.py) · [适配器](../strata/studio/model_protocols.py) · [完整接入与验收](MODEL_PROVIDERS.md)

## 新增一个研究模式

1. 写一个接收 `Research` 的普通函数。通过 `collect`、`tool`、`write`、`review` 复用现有的检索、引用和检查点，返回与 `write()` 相同的报告结构。
2. 在 [modes.py](../strata/studio/modes.py) 的 `MODES` 登记稳定 ID、菜单名称和执行函数。需要隔离解释器的模式可参照 CAMEL 的可用条件；新增 SDK 还需实现相应适配器并提供安装依赖。已保存任务用原 ID 查找模式，改显示名可保留原 ID。
3. 从研究台选择新模式，用合成资料核对报告引用和预期事件。浏览器从 overview 读取名称；没有专用拓扑图的模式会显示问题、策略名称和报告。

## 新增一个证据工具

1. 在 [tools.py](../strata/studio/tools.py) 写处理函数，在 `CATALOG` 加一条 `Tool(描述, 参数 schema, 处理函数)`。处理函数接收工具参数以及宿主提供的固定 HEAD、记忆作用域和仓库身份，返回带 ID、标题、来源、正文和 origin 的切片。可参考 `Registry.search_sources`。
2. 用 `obj(...)` 声明严格对象参数与边界。模型工具目录和服务端校验共用该 schema，例如整数范围可用 `{"type": "integer", "minimum": 1, "maximum": 4}`。联网工具在定义中设置 `requires_web=True`。本地确定性策略需要主动调用时，在对应策略里选择该工具。
3. MCP 的公开工具清单独立维护。需要对外开放时，再在 [mcp_server.py](../strata/studio/mcp_server.py) 加装饰器并复验 stdio 调用。
4. 测试一次有效调用、越界或多余参数，以及一次通过研究入口的运行。核对 `tool.result` 的来源 ID 出现在报告中；参考 [注册模式与整数工具的用例](../tests/test_studio.py)。
