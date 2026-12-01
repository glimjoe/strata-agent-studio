# Agent Note: 回环 HTTP 与本地协议适配的暴露边界

Status: implemented

## Problem

A2A 客户端遇到响应丢失时会重发同一条消息。任务先创建、消息映射随后写入的情况下，写入失败或进程中断会让重试创建第二个任务。

## Decision

幂等键是当前工作区内的 `agent:messageId`，在协议锁内查找。首次创建时，任务和原格式映射在同一工作区事务提交，随后投递执行；重复使用同一键返回原任务，顶层 JSON-RPC id 不负责去重。

线程池拒绝投递时，原任务进入 failed；提交后、执行前进程退出，重启时会标记为 interrupted。两种情况都可以沿用原 ID 恢复。

## Alternatives considered

仅用协议锁可以串行化并发请求，但在任务落盘和映射落盘之间中断会产生第二个任务。原映射与任务已位于同一 SQLite 数据库，一次事务即可保护二者，也能沿用原有消息记录。

## Consequences

同一消息可安全重试，客户端需为新请求分配新的 messageId。重发已失败的消息只会读回原任务，重新执行需要显式恢复。

## Verification

本轮[A2A 回归](../../../../tests/test_studio.py)模拟映射写入失败、并发重发、重启重发和线程池拒绝投递，核对任务数、原 ID 和恢复结果。[独立 A2A 客户端](../../../../tests/protocol_client.py)另经本机 HTTP 验证发现、提交、产物及按 ID 读回。
