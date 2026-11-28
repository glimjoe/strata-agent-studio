# 第二轮工程评审与改进需求

日期：2026-11-28（Asia/Shanghai）。状态：五份评审与独立审核完成，准备实现采纳项。

## 范围与完成条件

从 `d1981d481e299400ca5479af6212439a0f210886` 创建 `codex/pstack-round-002`。五位评审者统一使用基线 `5b48fcd773c46979dd3ec14a5c2cc4509e997d39`，期间不修改应用。该准备提交只增加评审说明和策略，应用与前序验收版本相同。五种视角从实际阅读、操作、运行与核实中提出改进，优先解决理解、操作成本、工程可靠性、评测及复现的具体问题。

| 阶段 | 完成条件 | 状态 |
| --- | --- | --- |
| Frame | 固定基线、五个隔离实例及报告路径 | 完成 |
| Fan out | 五种视角各有操作、证据、候选与覆盖缺口 | 完成，五份报告齐备 |
| Aggregate | Terra 审核，Sol 实现采纳项，新的 Terra 验收 | 审核完成，实现待执行 |
| Report | Issue、改动、适用检查与文档完整关联 | 待执行 |

每位最多提出两个证据充分的候选需求，不设最低数量。需求与缺陷分别归类。候选写明现有操作、障碍与证据、改进收益、最小范围、验收标准及不应实施的条件。已有能力先核实，重复项补到原 Issue。

## 角色记录

| 视角或阶段 | 请求模型 | 代理回执 | 结果 |
| --- | --- | --- | --- |
| 首次阅读与功能入口 | gpt-6-luna / high | /root/r2_luna_clarity | ISSUES，#7 呈现候选 |
| Agent 技术设计 | gpt-6-luna / high | /root/r2_luna_agent_design | ISSUES，#6 文档需求候选 |
| 后端可靠性 | gpt-6-luna / high | /root/r2_luna_reliability | ISSUES，#8 恢复诊断需求候选 |
| 评测可信度 | gpt-6-luna / high | /root/r2_luna_evaluation | ISSUES，#9 训练逐题对照候选 |
| 开发接手与复现 | gpt-6-luna / high | /root/r2_luna_handoff | PASS，无新增候选 |
| 需求审核 | gpt-6.1-terra / high | /root/r2_terra_triage | 完成，采纳 #6、#8、#9 |
| 实现 | gpt-6.2-sol / high | 待分派 | 待执行 |
| 独立验收 | gpt-6.1-terra / high | 待分派 | 待执行 |

模型参数由工具显式请求，工具未提供服务端模型标识时不声称核实底层模型。主代理加三个子代理的容量要求 Luna 按三加二分批。两位 Terra 使用不同新上下文。所有角色不再创建子代理。

## 隔离与证据

各评审者使用独立状态、端口和 Chrome 配置，原始合成证据保存在忽略目录 `.strata/qa/round-002/`。日常 8765 服务不参与评审，不读取个人配置或状态，只使用 local 策略，不调用在线模型及实时外部资料。

稳定报告位于本目录。失败观察需保留同一次操作的时间、请求最终状态和对应页面，未复现与受控故障分开。沿用 [工作流](../AGENT_WORKFLOW.md)，与 [总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3) 关联，不额外创建重复的流程 Issue。仅真实候选建立或补充具体 Issue。

## 审核与交付

收齐报告后记录候选、类型、审核理由、优先级、验收标准、采纳范围和延后队列。Sol 仅处理采纳项；所有交付改动关联 Issue、检查和工程文档。独立验收针对确切版本。没有推送、开 PR、合并或自动关闭 Issue 的步骤。

| 候选 | 来源 | 审核类别与结论 |
| --- | --- | --- |
| [#6 策略与后端执行说明](https://github.com/glimjoe/strata-agent-studio/issues/6) | Agent 技术设计 | 文档需求，P2 收窄采纳 |
| [#7 本地提交历史呈现](https://github.com/glimjoe/strata-agent-studio/issues/7) | 首次阅读与功能入口 | 呈现增强需求，P3 延后；未确认缺陷 |
| [#8 恢复尝试边界](https://github.com/glimjoe/strata-agent-studio/issues/8) | 后端可靠性 | 工程可诊断性需求，P1 收窄采纳 |
| [#9 训练阶段逐题对照](https://github.com/glimjoe/strata-agent-studio/issues/9) | 评测可信度 | 功能需求，P2 采纳；主代理查重后代交 |

五份报告：[首次阅读](round-002-clarity.md)、[技术设计](round-002-agent-design.md)、[可靠性](round-002-reliability.md)、[评测](round-002-evaluation.md)、[开发接手](round-002-handoff.md)。开发接手视角没有新增候选，已注明预装环境不等于干净安装验证。候选数量不作为评审通过条件。

[Terra 审核报告](round-002-triage.md) 给出逐项证据、范围与验收标准。Sol 只实现 #8、#9 和 #6 文档，不改 #7；后续新的 Terra 针对确切实现提交独立验收。四项均已在对应 Issue 留下审核结论。五位评审服务已关闭，原始证据保留；独立审核实例另行隔离。
