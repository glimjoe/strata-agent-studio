# MCP 探测截止与反馈实现

基线 `3c50faaf6adfea9697d55dd40a9c33768fd297d5`。本地实现版本由 `git log -1 --format=%H -- docs/qa/mcp-issue-005-implementation.md` 确认。本次复用既有实现者的上下文。初始分派请求 `gpt-6.2-sol`／high，工具接受参数，未返回服务端模型标识。[Issue #5](https://github.com/glimjoe/strata-agent-studio/issues/5) · [补充审核](mcp-issue-005-triage.md)

## 实现

MCP stdio 连接和整组协议往返共用 20 秒截止。探测超时后先解除取消作用域，再退出会话和传输，沿用 SDK 的 EOF、SIGTERM、SIGKILL 回收顺序。MCP SDK 1.30.0 在 POSIX 上分别给 EOF 和 SIGTERM 最多 2 秒等待，必要时发送 SIGKILL 并等待系统回收。连接保持的客户端随后收到 HTTP 504 与重试提示，提前断开时服务端仍执行截止和清理。页面点击后立即显示进行中，随后在结果区显示实际结果或错误，原按钮可再次点击。[设计记录](../../.agents/notes/implemented/bug-fix/2026-11-28-bounded-mcp-probe.md)

## 修复前后

| 检查 | 修复前 | 修复后 |
| --- | --- | --- |
| 真实 HTTP，客户端保持连接 | 子进程确认收到 `commit_history`，7 秒测试窗口内未响应 | 1 秒测试截止加真实 SDK 清理，收到 HTTP 504。线程与忽略 SIGTERM 的子进程在 5.01 秒退出 |
| 真实 HTTP，客户端提前关闭连接 | 达到 7 秒测试窗口时请求线程仍在 | 线程与子进程在请求开始后 5.02 秒退出 |
| 清理后重试 | 基线的正常探测可成功 | 真实探测返回 200、协议、工具、资源、提示与固定 Git HEAD 的提交结果 |
| Chrome 受控暂停 MCP 响应 | 请求等待时结果区没有进度文案，回归断言失败 | 可见等待提示。释放受控 504 后显示具体错误，按钮恢复；下一次真实探测显示完整结果，既有 A2A／ANP 操作通过 |

合成子进程在收到工具调用后写入 PID、忽略 SIGTERM，并延迟超过测试截止和清理窗口。测试等待标记后才断连或读取响应，检查服务端请求线程结束和 PID 消失。客户端等待窗口只用于限制测试自身。输出保存在本机忽略目录 `.strata/qa/mcp-005/sol/` 的 `red-python.log`、`red-browser.log`、`green-python.log`、`green-browser.log`、`green-studio-python.log`。

## 检查与边界

- WSL2 Ubuntu 24.04、Python 3.12.3、MCP 1.30.0、Node 24.19.0、Chrome for Testing 158.0.8127.88。状态、进程与浏览器目录均为临时隔离环境。
- `.venv/bin/python -m unittest discover -s tests -p test_mcp_probe.py -v` 通过，含两个断连条件与正常重试。`test_studio.py` 9 项通过。完整 `node tests/browser.mjs --studio`、`npm run verify-notes` 和 Git 差异检查通过。
- 自然发生的原始长等待原因仍未知。本次验证受控无响应的退出边界和 UI 反馈，完整套件和发布前的独立验收另行记录。[调查记录](mcp-issue-005-investigation.md)
