# Agent Note: 持久化小镇状态与居民专属对话记忆

Status: implemented

本篇于 2026-12-01 首次补录，核对代码基线为 `841b9e2a5adb96de2c388255496f67bb108a6b82`；日期不代表功能首次实现日。

2026-12-14 起仅保留为旧版实现记录。当前入口和历史数据范围见[移除演示](../simplification/2026-12-14-retire-demos.md)。

## Problem

小镇需要在推进时钟和居民对话后继续保留位置、关系与过去交流。若不同居民读到彼此的对话记忆，或记忆写入与世界更新脱节，界面呈现的角色连续性就失去明确依据。

## Decision

`Town` 在 `studio_objects` 的 `world/town` 中保存时钟、三位固定居民 `lin`、`he`、`su`、位置、好感、访问次数、关系与日志。推进由显式 `tick()` 触发，在进程内 `RLock` 下按固定地点移动；同地点相遇累加关系，日志仅保留最近 80 条。没有由该模块启动的常驻自治时钟。

对话接受已知居民、1–800 字消息及 local/openai 后端，只读取 `town:<居民ID>` 下最近八条记忆。local 回复复用最近交流片段；OpenAI 接收当前角色与该居民记忆。每次交流按关键词改变好感并限制在 -100 至 100。

玩家消息作为该居民的情景记忆，与更新后的世界状态在同一 SQLite 事务中保存。返回的 recalled 列表标记已读取的记忆 ID。研究工作区记忆与居民记忆通过 scope 分开；同一工作区没有另设玩家身份隔离。

## Implementation evidence

- [Town](https://github.com/glimjoe/strata-agent-studio/blob/eb9a87ae214791115d6d40b9c4ec3d8d0370d2c0/strata/studio/town.py)：初始化、`tick`、`speak` 与同事务保存。
- [Database](../../../../strata/studio/db.py)：`memories` 与按 `(kind,id)` 存取对象。
- [Studio HTTP](../../../../strata/studio/http.py)：读取小镇、推进和对话入口。

## Related notes audit

检索活跃笔记的小镇、居民、关系和记忆作用域主题，未找到同题旧决定、提案或被否记录。[知识与记忆基线](../architecture/2026-12-01-knowledge-and-memory.md) 记录通用作用域和研究资料契约，两篇互链；[仓库任务空间](../architecture/2026-11-28-repository-workspaces.md) 继续持有不同仓库的状态隔离。本篇不改变这些边界。

## Alternatives considered

无。所核对的源码和活跃记录没有保留小镇持久化与居民隔离的历史备选，不补造未发生的设计讨论。

## Consequences

显式推进和持久世界对象使用户可以继续已保存的小镇，居民对话记忆保持角色边界。代价是角色与地点固定、记忆只取有限最近记录，关系变化是规则模拟；角色隔离不是多用户权限控制。扩展为多玩家、自治调度或长期语义召回时，需要重新确定身份、时钟和记忆契约。

## Verification

`test_studio.py` 的 `test_town_memory_is_resident_scoped` 检查 lin 能召回专属消息、su 不串用该消息，并在 15 次 tick 后检查时钟与关系。`node tests/browser.mjs --studio` 包含推进与对话展示；历史[迁移复演](../../../../docs/MIGRATION.md)记录旧世界读回。

2026-12-01 本轮执行 `test_studio.py`，11 项通过、0 跳过，包含上述居民记忆与时钟检查。未运行浏览器、进程重启、迁移或并发场景，历史迁移结果没有计入本轮通过范围。
