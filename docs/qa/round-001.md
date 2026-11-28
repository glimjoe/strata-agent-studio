# 第一轮多代理用户体验

日期：2026-11-28（Asia/Shanghai）。状态：本轮完成，两项采纳问题通过独立验收。

后续更新：按用户要求完成 [#5 补充排查](mcp-issue-005-followup.md)、有界探测修复及日常服务重启。原实验报告的证据时间点已有更正；下文保留首轮结束时的审核与验收状态。流程是否继续的判断见 [流程评价](pstack-workflow-assessment.md)。

## 基线与范围

前序已验收的代码、文档与 WSL 准备记录固定为本地提交 `bb349b0b5177d2cf8ee3f2eb6af5bb961f5f6a4c`，分支为 `codex/pstack-round-001`。配置提交为 `447de2fa63147ae536ceef999480d954d7de8d00`，许可文本空白修正后，五位体验者统一使用基线 `9c7c56481bcf52cb2c493e058f2b39e1e9f52b50`，代码体验期间保持不变。以上均为本地提交。

使用五个独立状态目录、端口和浏览器配置，以 local 后端及合成数据体验。日常服务 localhost:8765 和个人资料不参与本轮。

## 阶段结果

| 阶段 | 完成条件 | 状态 |
| --- | --- | --- |
| Frame | 固定基线、配置角色、安装固定 pstack、准备五个实例 | 完成 |
| Fan out | 五种场景均返回实际体验报告，缺口明确 | 完成，五份报告齐备 |
| Aggregate | 审核、实现和独立验收有逐项交接结果 | 完成，#1、#4 独立 PASS |
| Report | Issue、代码、适用检查和文档记录可追溯 | 完成，报告、手册与决策笔记齐备 |

## 角色执行记录

| 场景／角色 | 请求模型 | 代理回执 | 结果 |
| --- | --- | --- | --- |
| 入门与配置 | gpt-6-luna / high | /root/luna_onboarding | PASS，另有恢复覆盖缺口 |
| 研究与任务生命周期 | gpt-6-luna / high | /root/luna_research | PASS，取消与恢复未覆盖 |
| 知识、记忆与工作流 | gpt-6-luna / high | /root/luna_knowledge | PASS，有界覆盖 |
| 旅行与小镇 | gpt-6-luna / high | /root/luna_scenarios | ISSUES，#4 |
| 训练、评测与协议 | gpt-6-luna / high | /root/luna_experiments | ISSUES，#5 待确认 |
| Issue 审核 | gpt-6.1-terra / high | /root/terra_triage | 完成，采纳 #1、#4 |
| 实现 | gpt-6.2-sol / high | /root/sol_implementation | 完成，#1、#4，4ef4947 |
| 独立验收 | gpt-6.1-terra / high | /root/terra_acceptance | 完成，4ef4947 的 #1、#4 PASS |

## 发现与交付

五份体验报告分别为 [入门](round-001-onboarding.md)、[研究](round-001-research.md)、[知识与流程](round-001-knowledge.md)、[旅行与小镇](round-001-scenarios.md)、[实验与集成](round-001-experiments.md)。体验者保留了明确的未覆盖范围，不把未执行的取消、恢复、在线调用或协议消息验证算作通过。

| 条目 | 来源 | 当前状态 |
| --- | --- | --- |
| [#1 长行资料截断](https://github.com/glimjoe/strata-agent-studio/issues/1) | 本轮前已有 backlog；知识体验者未覆盖长行边界 | P1 采纳，4ef4947 修复并独立 PASS |
| [#4 旅行表单天数越界](https://github.com/glimjoe/strata-agent-studio/issues/4) | Luna 场景体验 | P2 采纳，4ef4947 修复并独立 PASS |
| [#5 MCP 结果区保持占位](https://github.com/glimjoe/strata-agent-studio/issues/5) | Luna 实验体验，等待 10 秒未观察到结果 | 审核 4.352 秒、验收 2.414 秒各一次成功；needs-evidence / deferred，保持开放 |
| 无密钥提示后重新提交 local 的等待超时 | 入门报告覆盖缺口 | 独立一次 1.202 秒完成；原脚本焦点和等待条件不足以确认产品缺陷 |

[#2 旧检索响应覆盖新结果](https://github.com/glimjoe/strata-agent-studio/issues/2) 的修复已包含在体验基线，不重复计为本轮实现；本次完整 Studio 浏览器回归继续通过。

具体范围、逐项验收标准与复现方法见 [Terra 审核报告](round-001-triage.md)。Sol 只处理 #1、#4，#5 不作推测性修改；审核者已在四个相关 Issue 留下结论。

体验与审核报告固定为本地交接提交 `a11ece3fb83854ba07127815a662abbea3bd5c18`。此提交只增加本轮文档，应用代码与体验基线相同。实现者在同一隔离分支串行拥有应用代码写入，主代理维护汇总，避免并行修改应用造成证据漂移。

实现提交为 `4ef4947f48874bbda199ededb9aef8a6c4e15cf0`，具体改动、红绿证据、适用检查和文档同步见 [Sol 实现报告](round-001-implementation.md)。长行切片与行内偏移、索引格式 3 和启动重建属于 #1；旅行数值输入的必填、整数及范围约束属于 #4。实现者已在两条 Issue 评论本地版本及检查结果，未关闭 Issue。

## 独立验收与交付边界

[新的 Terra 验收报告](round-001-acceptance.md) 对修复提交独立操作：1816 字符长行导入后尾词可检索，真实数据库的四组长度及重复片段均保留；八种无效旅行输入提示后运行数不增加，两组边界和默认值均完成离线行程。既有上传需同标题重新导入原文，Git 旧索引在服务重启时自动重建；此前完成的报告保留原证据快照。

| 完整检查 | 独立结果 |
| --- | --- |
| unittest | 32 项、0 跳过，四个真实框架执行 |
| Git eval | 4/4 |
| Studio／Git／回放浏览器 | 三类均通过 |
| 独立 A2A／本地 MCP | 均通过；单次 MCP 成功不视为 #5 修复 |
| 三环境 pip check | 均通过 |
| Agent Notes／差异检查 | 通过；主代理流程笔记转换后再次校验通过 |

所有改动都有 Issue、适用检查和文档记录。流程决定由 proposed 转入 [implemented](../../.agents/notes/implemented/process/2026-11-28-pstack-feedback-workflow.md)。最终文档收尾没有修改应用代码。独立验收评论已分别写入 #1、#4；本地提交尚未推送，Issue 不因本地验收自动关闭。

本轮新增两个 Issue：#4 被采纳并修复，#5 延后补证据；另外修复一个原有 backlog #1。审核成功区分了需修改的产品问题、尚未解释的现象和自动操作脚本缺口。模拟体验仍以核心成功路径为主，下一轮可优先补取消／恢复、重启恢复、记忆实际进入上下文和 MCP 请求状态证据。在线模型、实时旅行、真实用户历史状态和远端 CI 不属于本轮验证。

## 配置与证据

pstack 固定上游提交 `2c4dcd319256508657e4bae0ab9a551ce548a4a5`，安装清单含 57 个技能。使用上游 `scripts/audit.py --skills-root .agents/skills` 校验通过；该检查验证技能结构，不验证项目自定义模型。项目角色 TOML 另外完成语法及模型名单核对。分派时显式传入模型、high 和 `fork_turns: none`，工具回执接受对应任务；工具未返回服务端实际模型标识，不能声称独立核验了底层模型。

五个服务均未配置应用模型密钥，使用独立状态和端口。浏览器烟雾检查已获取正确标题及基线截图。原始操作脚本、截图、页面正文和错误记录保存在被 Git 忽略的 `.strata/qa/round-001/`；稳定结论写入本目录的五份体验报告。GitHub 总跟踪为 [#3](https://github.com/glimjoe/strata-agent-studio/issues/3)。

五个体验服务和审核服务已按记录的 PID、工作目录、状态路径及进程组核实后关闭；验收结束后同样关闭其独立实例，原始证据保留。日常 localhost:8765 未重启，其已加载的 Python 模块仍为本轮前版本；需要使用后端修复时重启日常服务，Git 索引随后自动重建。

主代理收尾复验：37 个本地文档链接目标存在，6 篇决策笔记的树、格式与归档校验通过，差异无空白错误；应用与测试文件相对修复提交无新增改动。日常服务只读健康检查返回 HTTP 200、configured=true，未读取配置文件内容。
