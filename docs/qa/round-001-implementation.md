# 第一轮实现记录

分支 `codex/pstack-round-001`。体验应用基线 `9c7c56481bcf52cb2c493e058f2b39e1e9f52b50`，实现交接基线 `a11ece3fb83854ba07127815a662abbea3bd5c18`。实现版本由 `git log -1 --format=%H -- docs/qa/round-001-implementation.md` 确认。分派请求 `gpt-6.2-sol` / high 和新上下文，工具接受参数，回执未提供服务端模型标识。[独立审核](round-001-triage.md) · [本轮跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3)

## 长行正文

修复前，真实 `Knowledge.upload` 在临时数据库中截断 1801、1816 字符和混合长短行。Git 合成提交的一行有 3617 字符，索引只保存 1800 字符。1800 字符边界原本可保存。[Issue #1](https://github.com/glimjoe/strata-agent-studio/issues/1)

共享切片器保留长行的全部字符，片段上限为 1800 字符，优先在已有词边界处分割。来自同行的片段保持相同来源行号，行内偏移区分 ID。回归验证 1800／1801 字符、原始 1816 字符、重复片段 SQLite 持久化、混合长短行、靠近切点的 JSON 词和尾部检索。Chrome 完成了长行导入与尾词查询。同一提交的旧 v2 Git 索引在重启后重建并恢复尾词检索。已截断的用户上传需以同一标题重新导入原文。[切片决定](../../.agents/notes/implemented/bug-fix/2026-11-28-lossless-long-line-chunks.md)

## 旅行表单

修复前，真实 Chrome 点击提交 0 天，`overview` 中的行程运行数从 0 变为 1。表单现在使用数值输入的原生必填、范围和整数约束，在调用创建接口前报告无效字段。天数允许 1–5，预算允许 1–100000 元，直接客户端仍由旅行执行逻辑校验。[Issue #4](https://github.com/glimjoe/strata-agent-studio/issues/4)

浏览器回归分别提交两个字段的空值、小数、低于最小值和高于最大值。每个字段均触发含提示文案的 `invalid` 事件，行程运行数保持原值。1 天／1 元、5 天／100000 元及默认 2 天／900 元均生成离线行程，并显示天气与住宿来源。

## 实际检查

WSL2 Ubuntu 24.04、Python 3.12.3、Node.js 24.19.0、Chrome for Testing 158.0.8127.88。浏览器脚本使用新临时服务、临时 SQLite 和独立 Chrome 目录。移除子进程 `OPENAI_API_KEY` 环境变量并指向临时的空缺密钥路径。使用合成资料和 local 策略，日常实例保持原样。

| 检查 | 结果 |
| --- | --- |
| `.venv/bin/python -m unittest discover -s tests -p test_studio.py -v` | 9 项通过，含两项长行回归 |
| `.venv/bin/python -m unittest discover -s tests -p test_research_extras.py -v` | 7 项通过，LangGraph、AutoGen、AgentScope、CAMEL 均执行 |
| `node tests/browser.mjs --studio` | 通过知识、旅行及 Studio 其他既有路径 |
| `npm run verify-notes`、`git diff --check` | 通过笔记与差异检查 |

原始失败断言和通过输出的摘录保存在本机忽略目录 `.strata/qa/round-001/implementation/`。文档同步到[使用手册](../USER_GUIDE.md)、[测试指南](../TESTING.md)、[本机接口](../INTERFACES.md)和[既有验收记录](../ACCEPTANCE.md)。本阶段检查覆盖本地修复，独立验收、完整套件和远端 CI 另有验证范围。实时旅行、在线模型及个人历史工作区未纳入本阶段。审核延后的 [#5](https://github.com/glimjoe/strata-agent-studio/issues/5) 保持开放。[#2](https://github.com/glimjoe/strata-agent-studio/issues/2) 的已有检索竞态修复继续由 Studio 回归覆盖。
