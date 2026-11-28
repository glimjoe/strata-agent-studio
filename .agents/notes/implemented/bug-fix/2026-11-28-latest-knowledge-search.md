# Agent Note: 知识检索只呈现最新查询的响应

Status: implemented

## Problem

Studio 浏览器第二次验收在导入 Browser evidence 后搜索 fixture archive 时超时；第一次验收可通过该步骤。知识页面在显示输入框后异步执行默认 ReAct 查询，用户的新查询可能在默认请求完成前发出。两个响应都无条件替换同一结果区域，因此较晚返回的旧查询可能覆盖新结果。

## Decision

每个检索视图维护递增请求序号，只有最近发出的查询可以更新该视图的结果。浏览器验收延迟导入后的默认检索响应：先完成用户查询并确认命中，再释放默认响应，并断言新查询结果仍保留。

## Related notes audit

现有 [训练等待](../testing/2026-11-28-training-browser-wait.md) 调整 CPU 训练的功能验收上限，与检索响应顺序无关，保留并引用。[WSL2 运行验收](../process/2026-11-28-wsl-runtime-and-verification.md) 记录本次发现环境，保留并互链。没有旧检索并发提案或决定需要吸收。

## Alternatives considered

- **只让测试等待默认检索结束再输入**：修改范围最小，可以减少测试碰撞。但真实用户同样可以在初始请求未完成时输入，等待只会掩盖界面竞态，因此不采用。
- **禁用输入直到每次请求完成**：不产生并发请求，顺序简单。但慢请求会阻挡用户改查其他词，故保留输入能力并忽略过时响应。

## Consequences

- **收益**：默认查询或用户的较早查询晚返回时，界面仍呈现最新查询的结果，用户可以继续输入，不必等待旧请求。
- **代价与边界**：过时请求仍在服务端执行，本次不引入取消机制。每个检索视图维护自己的序号，不修改后端接口或排序；未来增加分页或查询合并时需重新检查结果区域归属。

## Verification

- 浏览器回归延迟默认 ReAct 响应，先确认 fixture archive 查询命中，再释放旧响应。修复前稳定触发 A stale default search must not replace the latest query results 断言失败。
- 每个检索视图增加请求序号，并只由最新序号更新 hits 后，相同回归场景通过。
- 修复后的 Studio、Git、静态回放三类完整浏览器验收均通过；跟踪记录为 [GitHub issue #2](https://github.com/glimjoe/strata-agent-studio/issues/2)。代码尚在本地工作区，issue 保持打开。
