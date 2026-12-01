# Agent Note: MCP 探测截止与可重试反馈

Status: implemented

## Problem

协议中心点击 MCP 探测后，原来的占位文案一直保留到响应到达。探测路由没有整体截止时间，受控 MCP 子进程不答复工具时，即使 HTTP 客户端提前断开，请求也继续等待。首轮快照显示最终成功，其自然长等待原因未定位。[Issue #5](https://github.com/glimjoe/strata-agent-studio/issues/5)

## Decision

从创建 stdio 连接到工具调用返回共用 20 秒截止时间。探测超时后先解除取消作用域，再退出已进入的会话和传输，使 SDK 能执行进程回收。MCP SDK 1.30.0 在 POSIX 上关闭 stdin 并等待最多 2 秒，再给 SIGTERM 最多 2 秒，然后按需 SIGKILL。清理完成后，仍连接的客户端收到 HTTP 504 与重试提示。协议结果区展示等待、成功或错误，原按钮在请求结束后恢复。

## Related notes audit

本轮的 MCP 诊断测试笔记记录如何复验自然等待与故障注入，和本篇的运行时决定互补。[多代理流程](../process/2026-11-28-pstack-feedback-workflow.md) 记录此前推迟此项的原因。[WSL2 运行验收](../process/2026-11-28-wsl-runtime-and-verification.md) 记录环境和正常探测。活跃笔记没有同主题的截止与反馈决定。

[本地协议基线](../architecture/2026-12-01-local-protocol-boundaries.md)补录 HTTP、MCP、A2A 与消费者边界；probe 的截止、清理和反馈理由继续由本篇维护。

## Alternatives considered

- 浏览器请求设置取消时间可以尽早恢复页面操作。断连注入表明服务端仍在等待并保有 stdio 子进程，故由服务端请求路径执行截止和清理。
- SDK 会话读取超时可以限制单次往返，但数次请求依然分别消耗预算，子进程创建也在读取计时之外。一次截止时间覆盖整个探测操作。

## Consequences

无响应探测有明确的执行预算，HTTP 客户端断开后也能按预算清理，用户可见当前操作状态。连接缓慢或机器资源紧张时，超过 20 秒的探测会失败并允许重试。关闭连接可能仍要等到服务端截止，返回超时前也会消耗 SDK 的清理宽限。此预算只用于协议中心的 MCP 探测。

## Verification

真实本地 HTTP 和 stdio 回归在收到工具调用后阻塞并忽略 SIGTERM。设置 1 秒截止的两个场景分别验证 HTTP 504、断开后回收、线程结束、PID 消失以及下一次真实探测成功。Studio Chrome 回归暂停响应以验证等待提示，释放受控超时响应后使用真实请求重试。
