# 第二轮独立验收

日期：2026-11-28。应用提交 `67ef3abaec81e1c6b9b20b497c8ff7abd60c543d`；体验基线 `5b48fcd773c46979dd3ec14a5c2cc4509e997d39`；实现交接基线 `13db0a5b1c6bcae646984a343b51f5bfdfb44c54`。独立验收使用新上下文，请求 `gpt-6.1-terra / high`，工具接受请求参数，但未返回可核实的服务端实际模型 ID。关联 [审核记录](round-002-triage.md)、[实现记录](round-002-implementation.md)、[总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3)。

验收服务使用独立状态目录、local 后端及合成数据，overview 的 HEAD 与上述应用提交一致，`configured=false`。Chrome 截图、脚本、API 收据和完整日志保存在本机忽略目录 `.strata/qa/round-002/acceptance/`。以下不把源码阅读、替身或测试结果表述为在线模型验收。

## 逐项结论

### [#8 恢复尝试边界](https://github.com/glimjoe/strata-agent-studio/issues/8)：PASS

独立 Chrome 与 API 一次有效路径：创建种子 17 的训练、取消至 `cancelled`、在详情点击“恢复运行”、等待完成，再重开详情。运行 `9b3a2bdac82f4b0186b39d1161379599` 的创建、取消与完成记录具有相同 ID、request 和固定 HEAD。持久事件为 seq 1 `run.cancelled`、seq 2 `run.resumed`（`kind=training`、`replay=from_start`）、seq 3–14 训练指标、seq 15 `run.completed`；重新打开页面可见取消、恢复和完成。界面倒序显示，但历史关系可辨。截图 `cancelled.png`、`completed.png` 与 `receipt.json` 为本次收据。

完整单测中三条恢复用例均通过：研究使用受控模型替身，先失败再恢复，验证实际检查点命中产生 `checkpoint.replay`；四个并发恢复请求只产生一个开始事件；训练锁前取消不产生恢复开始事件。这些是受控测试，并非真实在线模型或进程崩溃验收。另对照 `service.py` 与 `db.py`：训练先取锁，`claim_run` 在同一数据库连接事务内条件更新 queued→running 并追加事件；未认领不会追加。研究边界只声明尝试匹配，实际复用由 `checkpoint.replay` 表示；其他类型标记 `from_start`。本次未单独执行旅行恢复、池内排队取消或事务故障注入；不声称外部操作 exactly-once。

### [#9 三阶段逐题比较](https://github.com/glimjoe/strata-agent-studio/issues/9)：PASS

上述真实 CPU 训练的持久结果 initial、SFT、GRPO 各 24 题。独立 Chrome 打开同一运行的逐题弹窗，显示 prompt、expected、各阶段 actions、reward、pass；在 390px 下重开同一历史运行，选择第二题，将三个阶段动作与奖励及题目键对照同次 API 数据，关闭弹窗，记录到 `mobile-receipt.json`，无写请求和 JS 异常。完整 Studio 浏览器回归另一次运行覆盖三阶段、GRPO 完整数据、重排 SFT、缺失初始阶段的回退及移动交互；重排与缺失使用受控响应变换，不能当成真实旧数据库实例。查看本次历史数据不重新训练或调用模型。此小型留出集不代表模型通用能力。

### [#6 策略和后端说明](https://github.com/glimjoe/strata-agent-studio/issues/6)：PASS

对照 `research.py`、`frameworks.py`、`bridge.py`、`worker.py`、工作流执行与校验，以及 `USER_GUIDE.md`、`ARCHITECTURE.md`、`INTERFACES.md`：手册矩阵列出 simple、react、plan、reflection、team、workflow、langgraph、autogen、agentscope、camel 共 10 模式，分别说明输入/交接、本地与 OpenAI 的决策和模型参与、输出与停止或分支。源码中的规则/自适应检索、计划与审稿分支、图执行、四角色轮次、隔离进程与两轮角色对话对应表格。架构和接口同步说明恢复事务、重放事件与协议语义。未见新增策略或训练算法改动；以上是源码与文档核对，非线上模式运行验收。文档及本报告只记录工程事实。

[#7](https://github.com/glimjoe/strata-agent-studio/issues/7) 为已审核延后的呈现增强，本轮不验未实现的需求；原始来源可展开，不认定原文丢失。

## 检查记录

| 检查 | 结果、实际耗时或限制 |
| --- | --- |
| unittest discover | exit 0；35 项，0 skipped，测试报告 43.476 秒，命令墙钟 49 秒；四个真实 SDK 用例均执行 |
| `strata.py eval` | exit 0，4/4，2 秒 |
| `tests/browser.mjs --studio` | 首次 exit 1，12 秒内未取得服务 URL；干净环境复跑 exit 0，三行 PASS，覆盖恢复、逐题和 Studio 全流程；复跑耗时未记录 |
| `tests/browser.mjs` | exit 0，6 秒 |
| `tests/browser.mjs --replay` | exit 0，3 秒 |
| 独立 A2A SDK 客户端 | exit 0，3 秒，发现、任务和 artifact 通过 |
| MCP probe | exit 0，4 秒，返回协议、`commit_history`、`strata://workspace` 和调用结果 |
| 主、AgentScope、CAMEL 的 pip check | 均 exit 0，分别 1、2、2 秒 |
| `npm run verify-notes` | exit 0，1 秒 |
| `git diff --check` | 首次脚本 exit 129，末行 `--check` 后带 CR；直接重跑 exit 0，Git 提示现有总报告的换行转换警告 |

首次 Studio 超时只证明 12 秒内未收到服务 URL，原因未确定。另一个干净启动探针在 10.098 秒输出首行，但该行并非 URL，不能据此推断首次服务故障或完成就绪耗时。原脚本字节确认 export 行无 CR，故不能归因于 Python 路径；仅末行 diff 参数带 CR。重跑命令使用绝对 `PYTHON` 与指定 `CHROME_BIN`，完整日志另存 `studio-rerun.log`。最初独立操作脚本先后因按钮文案、异步状态等待和脚本表达式错误失败；保留各次日志，第四次有效运行上述同一 ID，不能把前次尝试当作成功。

未覆盖真实 OpenAI、实时旅行、自然进程崩溃恢复、干净机器安装及在线模型质量；独立服务仍为本地合成环境。所有验收针对上述确切应用提交，后续应用代码变化需要重新判断适用性。
