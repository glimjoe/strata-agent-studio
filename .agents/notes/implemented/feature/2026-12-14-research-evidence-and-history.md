# Agent Note: 让研究使用命中原文并能找回旧任务

Status: implemented

## Problem

在 eb9a87a，最近提交位于模型收到的前缀之外。知识切片末尾的答案也可能缺失。本地追问只沿用导航关系，全部记录只读最近 80 条。

## Decision

按问题选取预算内的原文窗口，最近提交优先保留最新记录。追问复用父问题和资料线索，文档变更从固定 Git 版本读取。历史沿用总览首屏，以任务 ID 读取更早的记录。

## Related notes audit

检索三个活跃状态。[知识与记忆](../architecture/2026-12-01-knowledge-and-memory.md)、[摘录定位](2026-12-01-local-answer-excerpts.md)、[工作台](2026-12-01-question-first-workbench.md)和[研究执行](../architecture/2026-12-01-studio-research-runtime.md)分别保留预算、引用、导航和检查点决定。本篇补充证据截取、追问与历史分页。协议、模型配置、双版本对比及流程记录各有独立范围，没有同题待实施或被否方案。相关记录见 [#7](https://github.com/glimjoe/strata-agent-studio/issues/7) 与 [#16](https://github.com/glimjoe/strata-agent-studio/issues/16)。

## Alternatives considered

提高总预算便于部署，但无法修正单条证据截断和历史顺序。加载全部任务只需一次请求，长期使用会让每次总览都携带全部历史输入。

## Consequences

研究员和写作者在各自的 900 和 1500 字上限内读取命中处，原文偏移用于历史高亮。父问题参与本地查询，父问题和上一回答首段只为同分摘录排序。这样能区分部分指代，仍可能匹配多个主题。最近提交的文档追问只比较固定 HEAD 起至多 12 个主线提交的路径，拒绝浅克隆和沿用不同 HEAD 的上一次范围。保存的路径清单可能超过首屏摘录，需展开来源。任务列表按工作区内原 ID 对应的行号翻页，每 80 条多一次请求，期间新建的记录不改变下一页起点。

## Verification

[研究入口回归](../../../../tests/test_studio.py)覆盖模拟模型两次输入、文末原句及偏移、两份项目资料的追问、真实合成提交的路径与版本变化、分页中插入任务。[浏览器回归](../../../../tests/studio-browser.mjs)从首页追问并在创建 81 条新记录后翻页打开旧报告。模拟模型仅确认输入和调用行为。
