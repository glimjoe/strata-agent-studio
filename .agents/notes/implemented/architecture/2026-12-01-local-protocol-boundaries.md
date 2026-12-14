# Agent Note: 回环 HTTP 与本地协议适配的暴露边界

Status: implemented

本篇于 2026-12-01 首次补录，核对代码基线为 `841b9e2a5adb96de2c388255496f67bb108a6b82`；日期不代表功能首次实现日。

## Problem

A2A 客户端遇到响应丢失时会重发同一条消息。任务先创建、消息映射随后写入的情况下，写入失败或进程中断会让重试创建第二个任务。

同一工作室通过浏览器、MCP、A2A 和低代码消费者暴露能力。协议名相同不意味着支持所有传输方式；客户端还需要分清 HTTP 成功、任务完成、请求去重及所处仓库，避免重复运行或读错结果。

## Decision

线程池拒绝投递时，原任务进入 failed；提交后、执行前进程退出，重启时会标记为 interrupted。两种情况都可以沿用原 ID 恢复。

HTTP 服务只绑定 `127.0.0.1`，校验带实际端口的 Host 以及存在时的同源 Origin。POST 接受 JSON 对象，Studio 请求体上限 65,536 字节。单用户回环服务没有多租户账号认证；这些检查不是面向公网部署的完整访问控制。

Studio HTTP 的任务、事件、SSE 和下载指向入口解析的固定工作区。SSE 的序号属于 `studio_events`，可以续订；浏览器断开订阅不取消后台任务。`/w/<仓库ID>/` 的隔离与无前缀兼容规则继续由[仓库任务空间](2026-11-28-repository-workspaces.md)维护。

MCP 使用 stdio 子进程与官方 SDK。服务显式注册三个研究工具、`strata://workspace` 资源和 `research` 提示；研究 Registry 的目录与 MCP 暴露面分别维护，新增一方不会自动注册另一方。HTTP probe 实测初始化、工具/资源/提示列表以及一次 `commit_history`；20 秒截止与清理行为继续由[MCP 截止决定](../bug-fix/2026-11-28-bounded-mcp-probe.md)持有。

A2A 是 v0.3 JSON-RPC，提供 `message/send`、`tasks/get` 和 `tasks/cancel`，内置研究服务提交 local 任务。卡片明确不支持 A2A streaming 和 push。

幂等键是当前工作区内的 `agent:messageId`，在协议锁内查找。首次创建时，任务和原格式映射在同一工作区事务提交，随后投递执行；重复使用同一键返回原任务，顶层 JSON-RPC id 不负责去重。

## Consumer contract

| Studio 状态 | A2A 状态 |
| --- | --- |
| queued | submitted |
| running / cancelling | working |
| completed | completed |
| failed | failed |
| cancelled | canceled |
| interrupted | input-required |

A2A 默认 blocking 最多等待约 75 秒，结果转为文本 artifact。ANP 提供本地登记、JSON-LD 描述和发现，没有完整的远程身份、认证或跨网络调用实现。OpenAPI 与 n8n 导出研究 HTTP 契约；n8n 是未启用的手动触发器加 HTTP 请求定义。

`/integrations/research` 默认 local，最多同步等待约 90 秒，仍在处理时由消费者轮询返回的 `result_url`。HTTP 200 只表示读取或集成请求成功，任务仍需检查 `status` 与 `error`。远端平台中的 localhost 指向其自身，导出定义不提供外网可达性。

## Implementation evidence

- [HTTP 边界](../../../../strata/server.py)、[Studio 路由](../../../../strata/studio/http.py)：入口、SSE、probe 和任务读取。
- [MCP 服务](../../../../strata/studio/mcp_server.py)、[探测客户端](../../../../strata/studio/http.py)：stdio 注册和会话。
- [A2A/ANP](../../../../strata/studio/protocols.py)、[低代码定义](../../../../strata/studio/integrations.py)：幂等、映射与实际导出范围。

## Related notes audit

检索活跃笔记的协议、MCP、A2A 和低代码主题。[MCP 截止决定](../bug-fix/2026-11-28-bounded-mcp-probe.md) 与探测部分重叠，互链并保留；[MCP 诊断](../testing/2026-11-28-mcp-probe-diagnostics.md) 记录排查方法，独立保留。[仓库任务空间](2026-11-28-repository-workspaces.md) 负责作用域契约，[旅行基线](../feature/2026-12-01-travel-mcp-planning.md) 记录原消费者，当前范围见[移除演示](../simplification/2026-12-14-retire-demos.md)。没有需要否决或归档的旧方案。

## Alternatives considered

仅用协议锁可以串行化并发请求，但在任务落盘和映射落盘之间中断会产生第二个任务。原映射与任务已位于同一 SQLite 数据库，一次事务即可保护二者，也能沿用原有消息记录。

probe 截止与仓库作用域的取舍见各自笔记。

## Consequences

同一消息可安全重试，客户端需为新请求分配新的 messageId。重发已失败的消息只会读回原任务，重新执行需要显式恢复。

消费者共享现有任务、状态和产物，协议差异可以通过显式映射核对。代价是各适配层的字段和链接需同步维护，stdio、HTTP SSE 与 A2A 的能力不能互相替代。重复 `messageId` 不适合提交新问题；公开部署、多用户身份和 ANP 完整网络互操作需要另行设计与验证。

## Verification

已有 `test_studio.py` 的 A2A 幂等用例、`test_research_extras.py` 的低代码与发现用例、`test_repository_workspaces.py` 的跨仓库协议隔离，以及 `test_mcp_probe.py` 的真实 HTTP/stdio 限时回收。独立 A2A 客户端入口为 `.venv/bin/python tests/protocol_client.py <BASE>`。

2026-12-01 补录基线时执行 `test_studio.py`，11 项通过、0 跳过，其中包含直接调用适配器的 A2A 幂等检查。未运行上述其他套件、HTTP/stdio、独立 SDK 客户端或公网互操作；不能把该适配器用例扩大为协议端到端通过。

本轮[A2A 回归](../../../../tests/test_studio.py)模拟映射写入失败、并发重发、重启重发和线程池拒绝投递，核对任务数、原 ID 和恢复结果。[独立 A2A 客户端](../../../../tests/protocol_client.py)另经本机 HTTP 验证发现、提交、产物及按 ID 读回。
