# Agent Note: 共享研究执行器、类型图与可重放步骤

Status: implemented

本篇于 2026-12-01 首次补录，核对代码基线为 `841b9e2a5adb96de2c388255496f67bb108a6b82`；日期不代表功能首次实现日。

## Problem

同一种研究模式曾分散在服务校验、执行分支和菜单中，工具的公开参数和实际校验也各自维护。另一个问题发生在任务结束时：订阅者收到完成事件后立即取消，可能在同一次执行中读到两个终态。

研究模式、第三方框架和工作流都需要调用证据工具、生成报告并在失败后继续。它们若各自管理来源、任务身份和恢复，用户就难以复核不同模式的结果，也容易把受理、执行开始和实际重放混为一谈。

## Decision

每个仓库工作区由一个 `Service` 绑定数据库、工具、模型和独占租约。提交时校验输入，在工作区发布锁内取得仓库、分支与 SHA 快照，保存 `queued` 后交给最多四个工作线程。父研究必须已经完成，其摘要进入新任务的工作上下文。[证据和历史](../feature/2026-12-14-research-evidence-and-history.md)说明父问题的使用与版本范围。重启将未结束任务标为 `interrupted`。

十种研究模式复用 `Research` 的采集、上下文、写作、审稿、来源与事件机制。`backend=local` 使用确定性检索和摘录；`openai` 使用 Responses 适配器，模型配置为 `gpt-6.1-terra` / `high`。工具名、参数和本轮学术检索开关由 `Registry` 再校验。OpenAI ReAct 收集最多三轮工具决策，每轮只执行前三项中的未重复调用。

写作只接受实际装入上下文的来源 ID。模型的引用列表必须属于该集合，正文中识别到的引用标记与列表一致；一次修正后仍无效则任务失败。最终结果保存所用来源副本。此校验检查引用归属与格式，不证明来源在语义上支持每个陈述。

工作流先校验 1–16 个节点、至多 80 条边、无环、无重复边、输入算子类型及唯一输出，再按拓扑顺序沿依赖传递结果与来源集合。写作节点必须取得上游检索证据，修订依赖草稿和审稿；图不是任意代码执行入口。

新增普通模式在 [MODES](../../../../strata/studio/modes.py) 绑定稳定 ID、显示名、可用条件和执行函数。新增研究工具在 CATALOG 将处理函数与参数 schema 绑定，模型目录和调用校验使用同一份定义。MCP 继续显式选择公开工具。

工作线程收尾时，在一个 SQLite 写事务中判定取消、保存结果或错误、追加终态事件。事务提交后才唤醒订阅者，稍后恢复可在原 ID 上追加下一次尝试。

## Framework and recovery boundaries

LangGraph 与 AutoGen 在主解释器中调用真实 SDK；AgentScope 与 CAMEL 在各自的 `.strata-envs/<框架>/bin/python` 中运行。隔离 worker 通过 `STRATA_RPC` 请求宿主执行规划、检索、审稿和修订，工具与模型调用仍由宿主持有。解释器隔离用于依赖兼容，不构成完整的操作系统网络隔离。

研究步骤缓存键由原任务 ID 加标签和输入摘要生成。恢复使用原 ID 与保存的输入，重新进入执行逻辑；只有匹配已落盘步骤时才发出 `checkpoint.replay`。取消在协作式检查点生效。训练与评测恢复从各自入口重做；恢复开始事件的事务边界由[恢复尝试决定](../feature/2026-11-28-visible-resume-attempts.md)持有。

## Implementation evidence

- [Service](../../../../strata/studio/service.py)、[Database](../../../../strata/studio/db.py)：提交、认领、终态和事件。
- [Research](../../../../strata/studio/research.py)、[Registry](../../../../strata/studio/tools.py)、[模型适配器](../../../../strata/studio/model.py)：研究模式、缓存和引用校验。
- [类型图](../../../../strata/studio/workflow.py)、[主环境框架](../../../../strata/studio/frameworks.py)、[桥接](../../../../strata/studio/bridge.py)、[worker](../../../../strata/studio/worker.py)：图执行和框架交接。

## Related notes audit

检索活跃笔记的研究、恢复、框架和检查点主题。[恢复尝试](../feature/2026-11-28-visible-resume-attempts.md) 与本篇部分重叠，互链并保留其原理由和验证；[仓库任务空间](2026-11-28-repository-workspaces.md) 继续持有跨仓库绑定与发布决定。[离线 SDK 验证](../testing/2026-11-28-isolated-local-sdk-verification.md) 持有无外发的验证方法，本篇不将 local 或解释器存在当作对应验证通过。[Git 证据引擎](2026-12-01-git-evidence-engine.md) 的乐观版本与研究缓存不同。没有被吸收的旧篇或过时提案。

## Alternatives considered

保留分支列表可减少初次开发的代码量，但新增模式须同步菜单、校验与调度，工具签名也会与实际参数校验分离。当前内置能力均随源码发布，两张静态表足以维护这些关系。事务收尾沿用已有认领流程的写入边界，避免客户端先看到成功事件、随后读到取消。

## Consequences

不同模式共享可读取的任务、来源与事件，图的输入边界在运行前可检查。统一底座也要求增加模式时遵循相同工具与产物契约。取消不是对正在进行的每个外部调用立即强杀；外部请求成功而本地缓存尚未保存时，恢复可能重复调用和计费。缓存重放的用量是研究结果中的记录，不单独证明本次恢复产生的账单。切换模型或步骤语义时应核对缓存键，不能承诺跨实现升级的任意检查点兼容。

额外成本是工具调用需要做 schema 校验，任务收尾短暂占用 SQLite 写锁。

研究还支持按任务固定连接、协议、模型与思考等级，模型检查点沿用原任务的选择。旧的 local 和 openai 入口继续可用。[模型服务接入决定](2026-12-01-model-provider-connections.md)

## Verification

`test_studio.py` 现有用例覆盖六个本地模式、图类型与环、无效引用、研究恢复、并发恢复与训练锁前取消。`test_research_extras.py` 的四框架用例检查完成、来源与框架事件，缺少依赖时会跳过。

2026-12-01 补录基线时执行 `.venv/bin/python -m unittest discover -s tests -p test_studio.py -v`，11 项通过、0 跳过；测试使用临时状态、本地策略与模型替身。四框架、真实 OpenAI、浏览器及网络行为未复跑。

本轮[研究回归](../../../../tests/test_studio.py)从正常提交入口运行临时模式和带整数参数的工具，核对参数边界与报告引用；独立数据库连接看见完成事件后立即取消，任务仍只有一个完成事件。[浏览器回归](../../../../tests/studio-browser.mjs)核对模式 ID 和显示名与服务响应一致。
