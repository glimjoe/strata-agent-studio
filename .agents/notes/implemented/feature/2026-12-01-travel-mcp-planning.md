# Agent Note: 单次 MCP 会话规划行程并保留价格缺口

Status: implemented

本篇于 2026-12-01 首次补录，核对代码基线为 `841b9e2a5adb96de2c388255496f67bb108a6b82`；日期不代表功能首次实现日。

2026-12-14 起仅保留为旧版实现记录。当前入口和历史数据范围见[移除演示](../simplification/2026-12-14-retire-demos.md)。

## Problem

行程需要地点、天气和住宿三个来源，但公开数据可能缺价格、超出预报日期或暂时失败。用户需要区分离线样例、实时信息、已知费用与实际可行性，不能把有日程结果当作价格和预算均已确认。

## Decision

每次旅行任务创建一个 MCP stdio 子进程与一个 `ClientSession`，完成一次初始化和工具发现后，并发调用 `travel_places`、`travel_weather` 与 `travel_lodging`。地点失败使规划失败；天气或住宿失败保留 unavailable 信息。三项操作不是三个独立 MCP 会话。

离线 fixture 只提供成都与杭州的固定地点、天气和住宿估算。实时来源通过 Open-Meteo 定位与天气、Wikipedia 地点检索和 Nominatim 住宿检索返回资料；住宿不提供实时房价，未知价格保留为空。`live_data` 控制来源模式，`backend` 另行控制是否用 OpenAI 补写说明；local 后端配实时来源仍会联网。

天数是 1–5 的整数，总预算是 1–100000 的整数。基础估算为每日 90 元加住宿估算乘以晚数；在剩余预算内，每天从城市中心出发，用地理直线距离选择最近的可负担地点，最多三个且跨日不重复。

结果返回来源模式、已知费用、天气、住宿和 notes。低于基础估算、未知价格、日期超出预报窗口或某天无可负担地点写入 notes，仍可返回完成的任务。没有候选地点才拒绝安排；`completed` 不保证真实行程可行。

## Implementation evidence

- [旅行工具与排程](https://github.com/glimjoe/strata-agent-studio/blob/eb9a87ae214791115d6d40b9c4ec3d8d0370d2c0/strata/studio/travel.py)：`TravelService`、`itinerary`。
- [MCP 消费者](https://github.com/glimjoe/strata-agent-studio/blob/eb9a87ae214791115d6d40b9c4ec3d8d0370d2c0/strata/studio/mcp_client.py)：同会话并发、来源错误降级和事件。
- [MCP 服务](../../../../strata/studio/mcp_server.py)：旅行三工具的注册与来源复用。

## Related notes audit

检索活跃笔记的旅行、预算、住宿和 MCP 主题，未找到同题决定、旧提案或被否记录。[MCP 截止决定](../bug-fix/2026-11-28-bounded-mcp-probe.md) 针对协议中心 probe，不能推为旅行会话的同一截止契约。[本地协议基线](../architecture/2026-12-01-local-protocol-boundaries.md) 记录通用暴露面，本篇记录其旅行消费者，分别保留。

## Alternatives considered

无。现有源码和活跃笔记没有保存单会话旅行排程的历史备选，本次不从实现推断选型经过。

## Consequences

工具调用与来源可以在一次会话内核对，离线样例可复现，缺价和降级不被隐藏。代价是贪心直线排程不包含交通时间、营业时间或订房确认，已知费用可能低于实际总支出。当前产品表达的是带缺口的估算；需要可执行旅行安排或预算硬约束时，应重访费用和可行性契约。

## Verification

`node tests/browser.mjs --studio` 已有旅行表单空值、小数与越界拒绝，以及 1/5 天、1/100000 元边界和默认离线行程。现有 Python 测试没有单独覆盖完整贪心排程与所有实时来源字段。

2026-12-01 本轮只核对旅行源码、消费者与现有浏览器断言，未运行旅行会话、浏览器或实时来源。离线浏览器通过也不能代替实时价格和行程可行性验证。
