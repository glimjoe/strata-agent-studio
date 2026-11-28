# 第二轮实现记录

分支 `codex/pstack-round-002`。体验应用基线 `5b48fcd773c46979dd3ec14a5c2cc4509e997d39`，实现交接基线 `13db0a5b1c6bcae646984a343b51f5bfdfb44c54`。运行 `git log -1 --format=%H -- docs/qa/round-002-implementation.md` 可定位实现版本。分派请求为新上下文、`gpt-6.2-sol`、`high`。工具接受参数，回执未提供可核实的服务端模型 ID。[需求审核](round-002-triage.md) · [总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3)

## 恢复尝试边界

基线运行三条恢复回归均按预期失败。等待训练锁时已报告 `running`，研究恢复首条事件为 `run.started`，并发恢复的评测在旧取消事件后直接开始记录 `eval.case`。后两条缺少可辨识的恢复边界。[Issue #8](https://github.com/glimjoe/strata-agent-studio/issues/8)

执行线程认领排队任务时追加 `run.resumed`，与 `running` 一起落盘。训练拿到共享锁才认领，锁前取消只留下取消事件。恢复请求继续使用同一任务 ID、输入和固定 HEAD。研究边界提示匹配检查点，实际复用由随后的 `checkpoint.replay` 标记。训练、旅行和评测的边界提示从任务入口执行。接口和详情都使用既有的持久事件序列。[使用手册](../USER_GUIDE.md#运行取消恢复与追问) · [接口手册](../INTERFACES.md#studio-http-速查) · [架构](../ARCHITECTURE.md#持久化与并发语义) · [决策笔记](../../.agents/notes/implemented/feature/2026-11-28-visible-resume-attempts.md)

三条 Python 回归通过，覆盖锁前取消、模型替身失败后的研究检查点命中及四个并发恢复请求。Chrome 实际取消 CPU 训练，再从详情页恢复，同 ID 完成。持久事件保留先前取消，追加恢复边界、新训练指标和完成事件。从历史实验重开后仍显示旧取消和恢复方式。

## 训练逐题对照

基线 Chrome 完成真实 CPU 训练，随后在“逐题弹窗可选择三阶段共同样例”的断言失败。原弹窗只展示最终阶段 JSON。[Issue #9](https://github.com/glimjoe/strata-agent-studio/issues/9)

原入口显示已保存样例的提示词和期望动作，以及三阶段对应的实际动作、奖励和通过状态。匹配键为提示词与期望动作。用户可展开 GRPO 的完整逐题数据。某阶段没有同题数据时，弹窗报告未保存。指标和预测使用原训练结果与检查点。[使用手册](../USER_GUIDE.md#训练与评测) · [决策笔记](../../.agents/notes/implemented/feature/2026-11-28-align-training-cases.md)

Chrome 把三阶段对照、总体指标和完整 GRPO 列表与同一运行的 API 结果核对。重开历史任务时，测试仅变换浏览器收到的响应，把 SFT 逐题数组逆序并移除初始逐题数组。选题后仍显示正确的 SFT 和 GRPO 数据，并报告初始结果缺失。该流程未发起写请求。390 像素视口下复验选题、阶段内容和关闭。

## 策略和后端说明

手册覆盖 10 种研究策略的输入、角色交接、模型参与、分支和停止条件。逐项对照 `research.py`、`frameworks.py`、`bridge.py`、`worker.py` 与工作流校验器。执行规则来自源码核对，本地用例覆盖运行路径。[使用手册](../USER_GUIDE.md#策略选择) · [Issue #6](https://github.com/glimjoe/strata-agent-studio/issues/6)

## 实跑检查

应用验证使用 WSL2 Ubuntu 24.04、Python 3.12.3、Node.js 24.19.0、隔离状态与 Chrome 配置。浏览器连接临时 Studio，后端使用 local。研究的故障和恢复由测试替身提供。

| 检查 | 结果 |
| --- | --- |
| `.venv/bin/python -m unittest discover -s tests -p test_studio.py -k recovery -v` | 基线三条断言失败，原因见恢复章节 |
| `.venv/bin/python -m unittest discover -s tests -p test_studio.py -v` | 实现后 11 项通过，含三条恢复回归 |
| `.venv/bin/python -m unittest discover -s tests -p test_research_extras.py -v` | 7 项通过，LangGraph、AutoGen、AgentScope、CAMEL 均执行 |
| `node tests/browser.mjs --studio` | 基线缺少共同样例选择。实现后完整 Studio 验收通过，覆盖取消恢复、错序、缺失数据、检查点预测及移动布局 |
| `npm run verify-notes`、`git diff --check` | 通过 |

终端实际输出摘录保存在本机忽略目录 `.strata/qa/round-002/implementation/`，文件名以 `-excerpt.txt` 结尾。

真实 OpenAI、实时旅行和服务进程异常中断后的恢复未验证。旅行恢复通过共享调度路径接入，本阶段未单独运行取消与恢复。完整套件及独立验收由下一阶段执行。[Issue #7](https://github.com/glimjoe/strata-agent-studio/issues/7) 留在延后队列。
