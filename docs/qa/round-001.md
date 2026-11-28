# 第一轮多代理用户体验

日期：2026-11-28（Asia/Shanghai）。状态：五位体验者与独立审核完成，准备实现采纳项。

## 基线与范围

前序已验收的代码、文档与 WSL 准备记录固定为本地提交 `bb349b0b5177d2cf8ee3f2eb6af5bb961f5f6a4c`，分支为 `codex/pstack-round-001`。配置提交为 `447de2fa63147ae536ceef999480d954d7de8d00`，许可文本空白修正后，五位体验者统一使用基线 `9c7c56481bcf52cb2c493e058f2b39e1e9f52b50`，代码体验期间保持不变。以上均为本地提交。

使用五个独立状态目录、端口和浏览器配置，以 local 后端及合成数据体验。日常服务 localhost:8765 和个人资料不参与本轮。

## 计划

| 阶段 | 完成条件 | 状态 |
| --- | --- | --- |
| Frame | 固定基线、配置角色、安装固定 pstack、准备五个实例 | 完成 |
| Fan out | 五种场景均返回实际体验报告，缺口明确 | 完成，五份报告齐备 |
| Aggregate | 审核、实现和独立验收有逐项交接结果 | 审核完成，实现待执行 |
| Report | Issue、代码、适用检查和文档记录可追溯 | 待执行 |

## 角色执行记录

| 场景／角色 | 请求模型 | 代理回执 | 结果 |
| --- | --- | --- | --- |
| 入门与配置 | gpt-6-luna / high | /root/luna_onboarding | PASS，另有恢复覆盖缺口 |
| 研究与任务生命周期 | gpt-6-luna / high | /root/luna_research | PASS，取消与恢复未覆盖 |
| 知识、记忆与工作流 | gpt-6-luna / high | /root/luna_knowledge | PASS，有界覆盖 |
| 旅行与小镇 | gpt-6-luna / high | /root/luna_scenarios | ISSUES，#4 |
| 训练、评测与协议 | gpt-6-luna / high | /root/luna_experiments | ISSUES，#5 待确认 |
| Issue 审核 | gpt-6.1-terra / high | /root/terra_triage | 完成，采纳 #1、#4 |
| 实现 | gpt-6.2-sol / high | 待分派 | 待执行 |
| 独立验收 | gpt-6.1-terra / high | 待分派 | 待执行 |

## 发现与交付

五份体验报告分别为 [入门](round-001-onboarding.md)、[研究](round-001-research.md)、[知识与流程](round-001-knowledge.md)、[旅行与小镇](round-001-scenarios.md)、[实验与集成](round-001-experiments.md)。体验者保留了明确的未覆盖范围，不把未执行的取消、恢复、在线调用或协议消息验证算作通过。

| 条目 | 来源 | 当前状态 |
| --- | --- | --- |
| [#1 长行资料截断](https://github.com/glimjoe/strata-agent-studio/issues/1) | 本轮前已有 backlog；知识体验者未覆盖长行边界 | 真实数据库复现，P1 采纳 |
| [#4 旅行表单天数越界](https://github.com/glimjoe/strata-agent-studio/issues/4) | Luna 场景体验 | 独立 UI 复现，P2 采纳 |
| [#5 MCP 结果区保持占位](https://github.com/glimjoe/strata-agent-studio/issues/5) | Luna 实验体验，等待 10 秒未观察到结果 | 独立一次 4.352 秒成功；needs-evidence / deferred，保持开放 |
| 无密钥提示后重新提交 local 的等待超时 | 入门报告覆盖缺口 | 独立一次 1.202 秒完成；原脚本焦点和等待条件不足以确认产品缺陷 |

[#2 旧检索响应覆盖新结果](https://github.com/glimjoe/strata-agent-studio/issues/2) 的修复已包含在体验基线，不重复计为本轮实现。后续按 Issue 更新审核理由、验收标准、实现版本及独立验收证据。

具体范围、逐项验收标准与复现方法见 [Terra 审核报告](round-001-triage.md)。Sol 只处理 #1、#4，#5 不作推测性修改；审核者已在四个相关 Issue 留下结论。

## 配置与证据

pstack 固定上游提交 `2c4dcd319256508657e4bae0ab9a551ce548a4a5`，安装清单含 57 个技能。使用上游 `scripts/audit.py --skills-root .agents/skills` 校验通过；该检查验证技能结构，不验证项目自定义模型。项目角色 TOML 另外完成语法及模型名单核对。分派时显式传入模型、high 和 `fork_turns: none`，工具回执接受对应任务；工具未返回服务端实际模型标识，不能声称独立核验了底层模型。

五个服务均未配置应用模型密钥，使用独立状态和端口。浏览器烟雾检查已获取正确标题及基线截图。原始操作脚本、截图、页面正文和错误记录保存在被 Git 忽略的 `.strata/qa/round-001/`；稳定结论写入本目录的五份体验报告。GitHub 总跟踪为 [#3](https://github.com/glimjoe/strata-agent-studio/issues/3)。
