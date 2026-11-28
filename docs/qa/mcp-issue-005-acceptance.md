# MCP #5 独立验收

验收应用提交 `366212ca0403a1d7e3793f0f9b2c5857a83f2fb1`。本次沿用首轮独立验收者上下文，与实现者分离，不是新建验收代理；原分派请求 `gpt-6.1-terra` / high，工具未返回服务端模型标识。验收在 WSL2 Ubuntu 24.04、临时合成仓库和隔离无密钥服务 `127.0.0.1:44111` 上进行，未访问日常服务、个人状态或在线模型。

## 受控故障验收

| 验收条件 | 结果与独立收据 |
| --- | --- |
| 真实 HTTP 保持连接、生产默认截止与回收 | **PASS**。独立脚本保留生产 `MCP_PROBE_TIMEOUT_SECONDS=20`，仅替换 stdio 子进程；合成子进程实际收到 `commit_history` 后记录 PID、忽略 SIGTERM，并自限 60 秒。24.023 秒收到 504 和中文重试提示；实际 PID 不存在，请求线程结束，均在测试 27 秒上限内。 |
| 提前断连后的回收 | **PASS**。完整 unittest 执行真实 HTTP 路由及 stdio 子进程的测试：注入 1 秒截止，在子进程确认收到 `commit_history` 后断开客户端；5.01 秒时线程和 PID 均退出。保持连接的同一测试也在 5.01 秒收到 504 并回收。该测试使用缩短的预算；上一项另行验证未修改的生产默认值。 |
| 正常重试 | **PASS**。生产默认截止的故障注入结束后移除子进程替换，再对同一个隔离服务发真实请求，HTTP 200 返回协议、工具、资源、提示以及合成仓库的实际 Git HEAD 来源。 |
| 浏览器等待、错误、重试 | **PASS**。独立 Chrome 对协议中心暂停一次 fetch，点击后结果区立即显示「正在连接 MCP 并读取 Git 提交…」；释放受控 504 后显示具体超时与重试提示，按钮恢复。再次点击走真实隔离服务，显示工作区资源与 Git 第一父链。浏览器异常为空。受控网络只验证 UI，进程回收依据上面的真实管道实验。 |

原体验的自然长等待仍未复现或定位：原快照最终显示成功，10 秒时没有对应独立收据。受控无响应证明修复边界，不能作为原自然现象已修复的证据。[调查](mcp-issue-005-investigation.md) · [审核标准](mcp-issue-005-triage.md) · [实现记录](mcp-issue-005-implementation.md)

## 回归

以下命令退出码均为 0，秒数为脚本记录的整秒墙钟时间；浏览器使用 `.venv/bin/python` 与 WSL Chrome。输出保存在 `.strata/qa/mcp-005/acceptance/checks/`，真实进程和浏览器证据分别在同目录 `default_deadline.log`、`ui.log` 及截图中。

| 检查 | 结果 | 秒 |
| --- | --- | ---: |
| `.venv/bin/python -m unittest discover -s tests -v` | 33 项通过、0 skip；LangGraph、AutoGen、AgentScope、CAMEL 真实 SDK 均执行 | 46 |
| `.venv/bin/python strata.py eval` | 4/4 | 1 |
| `node tests/browser.mjs --studio` | Studio 浏览器回归通过 | 35 |
| `node tests/browser.mjs` | Git 浏览器回归通过 | 7 |
| `node tests/browser.mjs --replay` | 三份回放回归通过 | 3 |
| `.venv/bin/python tests/protocol_client.py http://127.0.0.1:44111` | 独立 A2A SDK 发现、任务、产物通过；客户端发出弃用警告 | 2 |
| 本地 MCP HTTP probe | 正常返回协议、工具、资源、提示和调用结果 | 1 |
| 主环境、AgentScope、CAMEL 各自 `python -m pip check` | 三项均无依赖冲突 | 4、2、2 |
| `npm run verify-notes` | 8 篇笔记树与格式及归档校验通过 | 1 |
| `git diff --check` | 通过；该命令不检查未跟踪文件 | 2 |

## 文档和定向审阅

接口手册准确描述 20 秒整体截止、SDK 关闭 stdin 和 SIGTERM 各最多等待 2 秒、必要时 SIGKILL，以及提前断连后的清理；使用手册描述等待、超时重试。测试指南、实现记录和已实现决策笔记覆盖相应行为。清理时长还受系统调度和进程回收影响，不能保证 HTTP 恰好在 24 秒返回。

审阅 `scripts/diagnose_mcp.py`：成功判定检查协议、六个预期工具、工作区资源、research 提示及可解析且含 40 位 SHA 的非空 Git 历史；异常计入失败并使进程非零退出。状态路径必须存在，但存在性不能证明传入的是实际 MCP 数据库目录；进程统计还依赖 Linux `/proc`、可读取的命令行及精确路径匹配，因此必须按补充报告核实该目录，不能把错误目录的空结果当清理证据。此脚本的样本与计时不是性能优化对照。

流程评价区分事实与建议，约 39 分钟明确为含首次配置等活动的整轮墙钟时间，未计量 token 或费用，也未声称单代理对照收益；未发现必须更正的事实表述。这是定向文档审阅，未重新运行整轮多代理体验。
