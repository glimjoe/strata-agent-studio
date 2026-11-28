# 第二轮体验：评测可信度

状态：ISSUES（1 项需求候选，待审核；未验证缺陷）。这是 AI 模拟评审者对本地合成场景的工程观察，不是用户研究或模型能力结论。

主代理补充：连接恢复后，已对训练阶段对照方向查重并代交 [Issue #9](https://github.com/glimjoe/strata-agent-studio/issues/9)。下文保留评审者提交草稿时的网络失败记录，Issue 关联缺口已补齐。

## 基线与执行

- 基线：`5b48fcd773c46979dd3ec14a5c2cc4509e997d39`；隔离实例：`127.0.0.1:34207`，scenario `evaluation`；后端为 local。
- 请求模型参数：`gpt-6-luna` / `high`。代理工具接受了该参数，但没有返回可验证的服务端模型 ID；不据此声称确认了底层实际模型。
- 路径：从首页点击「训练与评测」；点击「启动评测」查看运行结果和案例；默认随机种子 17 点击「运行 SFT → GRPO」；打开训练运行后点击「查看逐题轨迹与奖励」。用同一 run 的 API 记录和源码核对界面表现。
- local eval 最初完成一次；为将训练结果收据写入同一脚本，我再次执行脚本时也再次触发了 eval。两次均在相同 HEAD 完成，第二次结构化收据保存在 `.strata/qa/round-002/evaluation/local-eval.json`，训练收据为 `.strata/qa/round-002/evaluation/training-seed17.json`。第一次的终端输出显示同样 8/8，未另存独立收据；不将重复运行当作额外样本或性能重复测量。
- CPU 训练运行一次，完成耗时约 18 秒（整个 harness 命令耗时 22.2 秒，包含浏览器启动和两次 eval；并非精确训练耗时）。运行记录 ID `15df1fe813a845f2a61504614f1f0222`，请求中 seed 为 17、HEAD 为上述固定基线。

## 覆盖结果

**Local Strata eval：PASS。** UI 选择 local 后提交，运行完成，8/8。8 项分别覆盖默认工作流拓扑数、提交工具 schema 的必填参数、非法工具参数拒绝、3 个固定检索查询命中、上下文有来源且不超过预算、以及固定 HEAD 出现在 Git 提交工具证据中。每项保存 expected、actual、pass 和耗时；该套件标为 `Strata local v1`，并非一次模型调用或外部 leaderboard 测量。手册已说明它测 8 项本地检查、OpenAI 才另加两项在线工具选择；这次没有在线调用。[用户指南](../USER_GUIDE.md#训练与评测)

**CPU 训练：PASS（功能可运行，能力外推不在本次结论内）。** seed 17 的返回结果为 72 个训练样例、24 个留出样例、10,438 个参数；三个阶段均对同一 24 条样例返回 prompt、expected、actions、reward 和 pass。此次初始为 0/24、SFT 为 14/24、GRPO 为 16/24。留出集为代码生成的固定组合，数据与算法代码可在基线 HEAD 复查；这只是课程用小型两步动作任务的结果，不表示一般语言模型、真实工具调用或生产 Agent 的表现。

**实际障碍（需求候选，不是缺陷）：**运行页标题展示三个阶段成功率和样本量。点击唯一逐题按钮后，弹窗内容来自 `r.grpo.cases`，只有 GRPO 的 24 行；同一返回对象中 `initial.cases`、`sft.cases` 也各有 24 行，但 UI 没有按 prompt 并排查看阶段差异的入口。用户能读到总体变化和最终案例，却要从运行 API/JSON 取数，才能判断哪些样例在哪个阶段由正确变为错误或相反。现有替代是查看最终 GRPO 列表并手动导出/对照整个 run JSON；代价是重复比对最多 24 个共同样例，也增加漏看回退项的机会。

## 候选需求（待审核）

**训练结果中按共同 prompt 对齐初始、SFT、GRPO 逐题结果。**

- 目标任务：解释留出集成功率变化，并检查训练阶段是否对某些任务类型产生回退。
- 收益：在同一结果页直接核验哪些提示词发生变化，降低判断阶段效果的手工成本。
- 最小范围：在现有逐题弹窗中增加阶段选择或同一行显示三个阶段的动作、奖励和正确性；直接复用已经持久化的 `initial.cases`、`sft.cases`、`grpo.cases`，不增加训练、模型调用或样本。
- 可观察验收标准：对一次完成的训练运行，用户可以按 prompt 对齐同一 24 条留出样例，查看三个阶段各自 expected、actions、reward、pass；现有总体成功率及既有结果仍与保存的 run 数据一致。
- 不应实施条件：如果该页明确只承担最终检查点演示，且使用者不需要归因阶段变化，则额外并排 UI 可能增加阅读负担；审核时可选择仅提供初始/SFT/GRPO 的逐题视图切换。
- 分类：需求候选，待审核。未发现已复现的评测计算缺陷。

### Issue 草稿（由主代理查重后决定提交）

**标题：**训练结果无法按留出样例对照 SFT 与 GRPO 前后的变化

**正文：**

训练完成后，运行页显示训练前、监督微调和 GRPO 的留出集成功率，也提供“查看逐题轨迹与奖励”。该入口只显示 GRPO 末态的 24 个案例。当前 run 结果已经保存初始、SFT 和 GRPO 三个阶段的同一组留出样例，但页面没有并排或切换查看三个阶段的入口。需要解释阶段指标变化或确认某类样例是否回退时，只能手动读取和对照整个运行 JSON。

最小改进是复用已保存数据，按共同 prompt 展示每阶段的预期动作、实际动作、reward 和 pass；也可以按阶段切换查看。无需额外训练或评测。

**验收标准：**

1. 已完成的训练运行可查看 initial、SFT、GRPO 三阶段的留出集逐题结果，并按相同 prompt 对齐。
2. 每个阶段显示该样例的 expected、actions、reward、pass；展示值与该 run 已保存的数据一致。
3. 页面顶部的样本量和成功率保持与 run 数据一致；不运行新的模型调用或训练。

**不应实施条件：**如果该面板只定位为最终检查点演示，且不需要分析阶段变化，可不增加三栏并排视图；至少可保留现有最终视图，并评估是否添加按阶段切换，以免增加密集表格的阅读负担。

**本次证据数据：**seed `17`；`train_size=72`；`test_size=24`；`initial.success=0/24`；`sft.success=14/24`；`grpo.success=16/24`。三个 `cases` 数组均有 24 条，字段为 `prompt`、`expected`、`actions`、`reward`、`pass`。训练 run 保存 `request.head=5b48fcd773c46979dd3ec14a5c2cc4509e997d39`。页面逐题弹窗只展示 `grpo.cases`。

## 查重、证据与缺口

- 关联本轮总跟踪：[Issue #3](https://github.com/glimjoe/strata-agent-studio/issues/3)，不另建流程 Issue。
- 评审者提交时具体 Issue 尚未建立：调用 GitHub issue 搜索连接器时遇到 transport/HTTP 连接失败，备用公开网页搜索也连接失败。主代理随后查重并代交 #9，见本报告开头补充。
- 本机证据：`.strata/qa/round-002/evaluation/local-eval.json`、`training-seed17.json`、`evaluation-page.png/.txt`、`local-eval-result.png/.txt`、`training-result.png/.txt`、`training-final-cases-dialog.png/.txt`。收据和截图仅在本机，不作为公共链接。
- 源码核对（固定基线，以下路径和行号仅供检出后查阅，不生成未推送提交链接）：`strata/studio/evaluation.py:8`（local eval 的计算与结果）；`strata/studio/training.py:32`（训练/留出集）、`:101`（三阶段评分）、`:203`（结果返回）；`strata/studio/web/studio.js:539`（逐题按钮仅传入 GRPO 案例）。
- 未覆盖：BFCL 需要在线模型与官方样本下载，本轮禁止调用；GAIA 格式评分是用户提供数据的字符串比较器，不是官方受限题库测评；双向盲评需 OpenAI 模型与两份相同问题的报告，本轮未运行；未对不同机器或不同参数进行公平比较，也未将运行时间当成性能结论。相关实现分别在 `strata/studio/benchmarks.py`，现有能力已由用户手册说明，不作为新候选。

## 结果

ISSUES：本地评测和训练路径均可运行，训练跨阶段逐题对照的需求候选有运行与源码证据；GitHub 查重和 Issue 关联已由主代理补齐。没有把 local 检查分数解释为模型效果，也没有证明外部基准或跨运行比较。
