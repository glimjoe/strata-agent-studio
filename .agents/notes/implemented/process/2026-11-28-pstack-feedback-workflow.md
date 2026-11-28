# Agent Note: 用 pstack 组织用户体验、Issue 审核、实现与独立验收

Status: implemented

适用范围：本篇保留首轮固定角色链与 pstack 安装、隔离和证据约定。固定链的默认地位已由[按任务范围协作](2026-11-28-task-sized-collaboration.md)部分取代，当前任务分工和触发方式以新决定为准。

## Problem

用户要求五个 Luna 从用户视角体验 Strata，把 bug 和需求提交 GitHub，再由 Terra 判断必要性、Sol 实现、另一个 Terra 独立验收，并要求所有改动有文档。仅分配角色不能保证问题可复现、需求有验收标准、状态相互独立或文档同步。

项目已有 WSL2、浏览器、GitHub Issue 读写及测试基础。启用流程前须固定前序改动，避免体验者面对变化的代码或个人状态，导致无法重现的问题与不明确的交付归属。

## Decision

pstack 用于开发协作层。采用社区 [HustleCoding/pstack-codex](https://github.com/HustleCoding/pstack-codex) 移植版，固定提交 `2c4dcd319256508657e4bae0ab9a551ce548a4a5`，在项目安装清单中的 57 个技能。原版参考为 [cursor/plugins/pstack](https://github.com/cursor/plugins/tree/main/pstack)。来源、清单与 MIT 许可放在 `.agents/pstack/`；技能依赖在 `.agents/skills/`，Git 忽略，换机按固定清单重装。

主代理按 swarm 的 Frame、Fan out、Aggregate、Report 组织有边界的单轮，项目配置优先于上游全局默认。Strata 自身的研究 Agent 与开发子代理职责分开。完整流程和门槛见 [工作流](../../../../docs/AGENT_WORKFLOW.md)。

### 角色与模型

| 角色 | 请求模型与强度 | 交接物 |
| --- | --- | --- |
| 模拟用户 × 5 | gpt-6-luna / high | 实际步骤、基线、预期与实际、证据、去重的 Issue 关联及覆盖缺口 |
| 独立审核 × 1 | gpt-6.1-terra / high | 必要性与采纳结论、范围、优先级及可观察验收标准 |
| 实现 × 1 | gpt-6.2-sol / high | 最小改动、失败到通过的回归、文档与确切提交 |
| 独立验收 × 1 | gpt-6.1-terra / high | 在修复版本按原始路径检查，逐项 PASS／FAIL／BLOCKED |
| 主协调者 | 当前主会话 | 调度、判断、缺口与结果汇总 |

角色定义保存在 `.codex/agents/`。本轮通过当前工具显式传入模型、high 和 `fork_turns: none` 分派；工具接受请求但没有返回服务端模型标识。角色名称和文件配置本身不能证明底层模型。两个 Terra 使用不同上下文，不复用实现者的结论作为验收证据。项目自定义代理参考 [Codex Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)。

### 并发、隔离与代码归属

当前容量为主代理加三个子代理，五个 Luna 分为三加二的有界批次。配置不能越过宿主容量；如需五位同时运行，须更换支持相应容量的环境并重新验证。子代理不继续分派，父代理管理全部角色与停止条件。

五个场景覆盖入门与配置；研究、追问与导出；知识、记忆与工作流；离线旅行与小镇；训练、评测、协议与移动宽度。模拟体验不代表真实用户研究，先操作产品及文档，再核实实现，需求不因代理偏好自动采纳。

体验基线固定为 `9c7c56481bcf52cb2c493e058f2b39e1e9f52b50`。各场景使用独立端口、状态与 Chrome 配置；审核与验收另起独立状态。原始合成资料和证据放在忽略目录 `.strata/qa/round-001/`，稳定结论放在 `docs/qa/`。不读取个人密钥和日常状态，不调用在线模型与实时外部资料。日常 8765 服务不重启。

Sol 串行独占 `codex/pstack-round-001` 分支的应用修改，其他角色只写分配的报告，主代理维护汇总。实现锁定提交 `4ef4947f48874bbda199ededb9aef8a6c4e15cf0`，独立验收针对该版本；之后影响产品的修改须重新验收。

### Issue 与文档门槛

真实发现先查重，不同问题独立建 Issue，重复发现补充已有记录。Bug 记录基线、操作、预期与实际、频率和证据；需求记录用户困难、价值及建议验收标准。信息不足标待补证据，不编造根因。审核按项目定位和实际证据采纳、延后或不采纳，Sol 仅实现已采纳且标准明确的项。验收失败回到同一 Issue。

每个交付改动关联 Issue、适用检查和准确的文档；行为与操作变化同步用户／开发手册，非平凡决定同步 Agent Notes。机械改动也在本轮记录，不编造取舍笔记。沿用现有 `docs/ACCEPTANCE.md`、功能手册和笔记校验，不另建平行决策体系。原始证据不作为无法访问的公开链接，不上传密钥与个人资料。

本轮使用 swarm 拆场景，复用 bug-fix 的复现与验证原则；独立审核保留 interrogate 的证据原则，但不额外启动上游默认评审小组。任何未返回基线与证据的体验结果须补查一次，仍缺失则记缺口，不能算通过。

Issue 已验收与远端交付分别记录。没有推送、开 PR、合并或自动关闭授权；本地通过不等于远端交付。常驻循环和在线调用另行明确范围，本次只执行一轮。

## Related notes audit

[WSL2 运行与验收](2026-11-28-wsl-runtime-and-verification.md) 提供环境和测试基础；[笔记门禁](2026-11-28-agent-notes-workflow.md) 提供记录规范；两项均保留，决定不变。[检索响应顺序](../bug-fix/2026-11-28-latest-knowledge-search.md) 属于此前应用修复，[训练等待](../testing/2026-11-28-training-browser-wait.md) 属于测试边界；均不被本流程取代。[长行切片](../bug-fix/2026-11-28-lossless-long-line-chunks.md) 记录本轮采纳的产品修复，与协作流程部分关联但职责不同。本篇由同名 proposed 转为 implemented，不新增第二套决定。

## Alternatives considered

- **直接用 Codex 子代理和已有规则**：依赖最少，同样能实现分工。采用 pstack 是为了复用整理后的工作流、交接和验证原则，并非独占能力；保留宿主工具作为实际执行层。
- **直接套用 pstack 默认模型与完整自动流程**：配置成本低，但不能满足用户指定的五 Luna、两 Terra、一 Sol、当前并发与发布边界，因此使用项目适配。
- **另写常驻多代理服务**：便于持续队列与恢复，但增加运行维护和权限成本。当前只验证一轮，无需新服务。

## Consequences

本轮完整展示两项修复的审核、实现与独立验收，以及一项延后补证据的状态处理。新发现 #4 被采纳，#5 未被推测性修改；已有 backlog #1 被明确标为原有问题后采纳。入门的自动等待超时经独立操作未确认为产品缺陷，不为展示流程编造新需求或拒绝案例。

代价是多角色交接、独立状态和报告增加时间与资源消耗，模型调用数量也多于单代理修改。模拟用户仍可能重复报告或提出偏好需求，审核必须持续以复现、定位与验收标准控制范围。覆盖缺口和服务端模型标识缺失仍需明示，不能由一次成功推及未覆盖范围。

当前配置是按需执行的一轮流程；持久技能目录需要换机重装，浏览器及运行材料属于本机依赖。持续运行还需另定队列、预算与停止条件，避免发现项不断自增。

## Verification

[首轮总报告](../../../../docs/qa/round-001.md) 关联五份 Luna 报告、Terra 审核、Sol 实现和独立 Terra 验收。[总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3) 记录配置与交付。

独立验收在 `4ef4947` 完成两项原始复现和 UI 边界，完整 unittest 32 项、0 跳过，四个真实框架均执行；Git eval 4/4，Studio／Git／回放浏览器、独立 A2A、MCP 及三个 pip check 均通过。首轮结束时 #5 为 needs-evidence／deferred，单次成功不表示修复了原始观测；后续调查及收窄修复见 [有界 MCP 探测](../bug-fix/2026-11-28-bounded-mcp-probe.md) 和 [诊断测试](../testing/2026-11-28-mcp-probe-diagnostics.md)。57 技能上游审计通过；流程笔记转换后继续执行笔记和差异门禁。
