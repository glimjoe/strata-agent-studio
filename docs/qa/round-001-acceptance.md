# 第一轮独立验收

验收应用提交：`4ef4947f48874bbda199ededb9aef8a6c4e15cf0`，分支 `codex/pstack-round-001`；体验源码基线 `9c7c56481bcf52cb2c493e058f2b39e1e9f52b50`。本验收是审核者以外的独立新上下文，请求 `gpt-6.1-terra` / high；分派工具接受参数但未返回服务端模型标识，不能据此核验实际底层模型。

在 WSL2 Ubuntu 24.04 的 `127.0.0.1:34265`、专用状态目录和独立 Chrome 配置运行，仅使用合成资料、local 策略和离线旅行。未使用个人状态、密钥、在线模型或实时旅行。以下结论针对上述提交的本地验收，不代表远端 CI、合并或发布结果。

## 验收结果

| Issue | 结果 | 本次独立证据 |
| --- | --- | --- |
| [#1 长行截断](https://github.com/glimjoe/strata-agent-studio/issues/1) | **PASS** | Chrome 实际导入 `x` × 1800 加 ` tailuniquetoken`，搜索尾词命中标题。独立 Python 使用真实 SQLite 分别写入 1800、1801、1816、5416 字符，读取正文长度分别一致，片段数为 1、2、2、4，ID 均唯一；混合长短行的正文与原始行号正确。完整 unittest 的 Git 合成提交回归执行并通过，验证长行行号、尾词、同 SHA 的旧 v2 索引在重启时升级。 |
| [#4 旅行表单](https://github.com/glimjoe/strata-agent-studio/issues/4) | **PASS** | Chrome 分别提交天数 0、6、1.5、空，以及预算 0、100001、1.5、空；八次均捕获非空原生字段提示，旅行运行数保持 0。1 天/1 元、5 天/100000 元、2 天/900 元各提交一次，均显示行程及天气住宿来源，运行数依次为 1、2、3。直接调用旅行执行逻辑确认上述越界、小数、空值及布尔值被拒绝，源码仍要求严格 `int` 和范围。 |

完整 Studio 浏览器回归还覆盖 [#2 检索响应竞态](https://github.com/glimjoe/strata-agent-studio/issues/2)；该修复已在体验基线中，本轮未重新实现。[#5 MCP 占位](https://github.com/glimjoe/strata-agent-studio/issues/5) 保持 **needs-evidence / deferred**：本次按接口手册对本地 probe 调用一次，2.414 秒返回协议 `2025-11-25`、六个工具、工作区资源与 research 提示，包含 `commit_history`；一次成功不能解释原先 10 秒占位，也不能证明该问题已修复。

## 完整本地检查

以下每项退出码均为 0；耗时为独立脚本按整秒记录的墙钟时间，原始输出保存在忽略目录 `.strata/qa/round-001/acceptance/checks/`。浏览器命令使用 `.venv/bin/python` 和 WSL Chrome for Testing，Studio 测试自行创建临时服务与状态。

| 命令 | 结果 | 秒 |
| --- | --- | ---: |
| `.venv/bin/python -m unittest discover -s tests -v` | 32 项通过，0 skip；LangGraph、AutoGen、AgentScope、CAMEL 的真实 SDK 用例均为 ok | 34 |
| `.venv/bin/python strata.py eval` | 4/4 案例通过 | 2 |
| `node tests/browser.mjs --studio` | Studio、检索竞态、旅行及移动布局通过 | 42 |
| `node tests/browser.mjs` | Git 证据、调查、恢复及移动布局通过 | 6 |
| `node tests/browser.mjs --replay` | 三份公开回放及移动布局通过 | 3 |
| `.venv/bin/python tests/protocol_client.py http://127.0.0.1:34265` | 独立 A2A SDK 发现、任务与产物通过；输出含客户端弃用警告 | 2 |
| `.venv/bin/python -m pip check` | 无依赖冲突 | 2 |
| `.strata-envs/agentscope/bin/python -m pip check` | 无依赖冲突 | 2 |
| `.strata-envs/camel/bin/python -m pip check` | 无依赖冲突 | 2 |
| `npm run verify-notes` | 6 篇笔记树和格式、归档清单通过 | 1 |
| `git diff --check` | 通过；运行时总报告为工作区修改 | 1 |

真实 UI 的脚本、截图、页面文本、浏览器错误记录和逐次提示见忽略目录 `.strata/qa/round-001/acceptance/`，数据库与 MCP 收据为 `direct.log`。浏览器异常记录为空。首次尝试批处理命令因 Windows 命令行展开导致 shell 语法错误，没有执行检查；上表为改用独立脚本后实际执行的结果。

## 文档与边界

修复提交的应用和测试改动对应 #1、#4；实现记录分别关联 Issue 和检查。使用手册描述完整长行、旧上传同标题重新导入、Git 旧索引自动重建及旅行字段约束；测试指南记录长行、行号和索引升级回归；接口手册记录旅行整数范围；已实现的长行决策笔记记录索引格式 3、取舍和重建。已分别在 #1、#4 留下本地独立验收评论，未关闭 Issue。

本次未验证在线模型、实时旅行、真实用户历史工作区或远端 CI；单次 MCP 成功不是稳定性证明。主代理仍需完成本轮总报告和流程决策笔记的最终收尾，若之后修改应用或使验收失效，应重新验证受影响路径。
