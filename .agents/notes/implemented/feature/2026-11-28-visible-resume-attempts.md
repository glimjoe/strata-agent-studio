# Agent Note: 在任务事件中标记恢复尝试开始

Status: implemented

## Problem

恢复沿用任务 ID 和事件序列。原训练轨迹在取消后直接显示新训练指标，查看者需要根据时间和事件顺序推断何时重新执行。研究恢复也需区分尝试开始与实际复用检查点。[Issue #8](https://github.com/glimjoe/strata-agent-studio/issues/8)

## Decision

恢复调度给执行线程传入恢复标记。线程以条件更新认领排队任务时，在同一事务中把状态改为 `running` 并追加 `run.resumed`。训练先获得训练锁再认领。任务继续使用原 ID、已保存的输入和固定 HEAD。

事件记录任务类型和重放方式。研究重新进入策略逻辑并尝试匹配已保存的工具、模型和部分步骤检查点，`checkpoint.replay` 表示一次实际命中。训练和评测走各自的任务入口。[旧版旅行](../simplification/2026-12-14-retire-demos.md)仅保留历史查看。

## Existing decisions

[轮次工作流](../process/2026-11-28-pstack-feedback-workflow.md) 记录体验和实现阶段的分工。[训练等待](../testing/2026-11-28-training-browser-wait.md) 记录测试的等待上限。两者各自保留。提出时检索三个活跃状态，未找到同主题的恢复事件决定。

[研究执行基线](../architecture/2026-12-01-studio-research-runtime.md)补录共享执行器和检查点机制；本篇继续持有恢复开始事件的原决定与备选。

## Alternatives considered

- 恢复接口受理就记录事件，可以立即观测请求。排在工作线程或训练锁后的任务可能在开始前就被取消，这个时点只能证明受理。
- 新建持久化执行尝试记录，支持直接查询每次尝试的起止状态。当前详情使用已有事件序号就可以呈现同一任务上的执行历史，新记录需要额外维护任务和尝试之间的一致性。

## Consequences

恢复边界与任务开始一同落盘。浏览器重开详情和其他事件消费者沿用原事件序列，重复受理请求无权单独写开始事件。训练对共享锁的等待现在计入排队。事件仅记录这次执行的起点和重放方式，缓存写入前退出仍可能导致重复外部请求。

## Verification

Studio Python 用例覆盖并发受理本地评测、恢复训练在锁前取消和替身模型失败后的检查点命中。Chrome 在临时工作区取消真实 CPU 训练、同 ID 恢复并重开详情，读回旧取消、新恢复和后续指标。运行命令见[实现记录](../../../../docs/qa/round-002-implementation.md)。
