# Agent Note: 本地两步策略训练与分范围评测

Status: implemented

本篇于 2026-12-01 首次补录，核对代码基线为 `841b9e2a5adb96de2c388255496f67bb108a6b82`；日期不代表功能首次实现日。

## Problem

展示 SFT、GRPO 和 Agent 评测时，训练对象、奖励与样本范围必须能复核。把本地小策略的得分、少量公开题目或格式评分当成通用模型能力，会使维护者误解系统实际训练和验证了什么。

## Decision

训练对象是本地 PyTorch 自回归小型 Transformer：32 维嵌入、单层四头编码器和六动作输出，不更新用于研究写作的 OpenAI 模型。四类概念与词、动词组合生成 96 个合成提示，其中 72 个训练、24 个固定留出；各阶段使用同一留出集。

策略生成两步动作，先选择类别对应工具，再输出 `verify`。奖励检查动作标签，首步正确且次步核验得 1.7，否则按错误类型扣分；不会实际执行所选业务工具。SFT 运行 24 步，随后 GRPO 运行 12 步，使用每组六次采样、组内标准化奖励、比例裁剪及参考策略 KL 约束。

完成训练后以临时文件替换保存 `policies/<任务ID>.pt`，包含参数、种子和动作标签。预测加载对应权重，最多读取八个已知词 token，贪心生成两步并返回实际注意力数值。所有工作区的训练与 HTTP 检查点预测共享进程内训练锁；恢复未完成训练从头执行，不接续优化器中间状态。

## Evaluation boundaries

| 入口 | 当前对象和结果边界 |
| --- | --- |
| CLI `eval` | 独立 Git 引擎的四个合成历史案例 |
| Studio 常规评测 | `Strata local v1` 的图、工具参数、检索、预算和固定 HEAD 检查；OpenAI 后端另加在线工具选择 |
| BFCL | 固定 revision 的三个 `simple_python` 样本，比较单次函数名和参数；需要网络下载与 OpenAI，不是完整榜单 |
| GAIA 格式评分 | 用户提供的参考答案与预测 JSONL，按 task_id 对齐后做数字、列表或字符串比较；不下载或运行官方题集 |
| 双向盲评 | 两份不同且已完成的同题研究，模型在两次交换顺序的比较中投票；一致才给 winner，否则 inconclusive |

训练三个阶段的逐题对照按[样例身份决定](2026-11-28-align-training-cases.md)处理，不为基线补录新增结果字段。

## Implementation evidence

- [训练与预测](../../../../strata/studio/training.py)：`dataset`、`reward`、`network`、`train`、`predict`。
- [调度和训练锁](../../../../strata/studio/service.py)、[HTTP 预测锁](../../../../strata/studio/http.py)。
- [本地评测](../../../../strata/studio/evaluation.py)、[BFCL/GAIA/盲评](../../../../strata/studio/benchmarks.py)：固定样本、评分和裁判范围。

## Related notes audit

检索活跃笔记的训练、奖励、留出集、BFCL 和 GAIA 主题。[逐题对照](2026-11-28-align-training-cases.md) 与结果展示相关，互链并保留其兼容语义；[训练浏览器等待](../testing/2026-11-28-training-browser-wait.md) 持有测试等待上限；[恢复尝试](2026-11-28-visible-resume-attempts.md) 持有执行开始边界。后两篇不被本篇取代。没有同主题旧提案或需要封存的决定。

## Alternatives considered

无。源码和活跃记录没有保存基础训练路线与样本评测的历史备选，不能把未实现的大模型训练或完整榜单虚构成当时被否决的方案。逐题展示的真实备选见原决定。

## Consequences

合成数据、固定留出集、奖励、权重和预测可按任务逐项检查，训练与远程研究模型的责任边界明确。代价是结论只适用于这个词表、两步动作与有限样本；注意力可视化也不证明模型推理的因果解释。共享锁串行化训练和预测，在线评测还依赖第三方可用性与账户权限。扩大任务分布、模型结构或评测覆盖时，必须重新定义数据与检查点兼容范围。

## Verification

`node tests/browser.mjs --studio` 已有 CPU 训练、三阶段逐题结果、检查点预测与注意力检查；`test_studio.py` 覆盖训练锁前取消与恢复认领；`test_research_extras.py` 覆盖 GAIA 对齐及列表边界。

2026-12-01 本轮执行 `test_studio.py`，11 项通过、0 跳过，训练相关检查使用替身验证调度与锁。未执行实际训练、权重预测、GAIA 套件、在线 BFCL 或模型盲评，不新增性能或分数结论。
