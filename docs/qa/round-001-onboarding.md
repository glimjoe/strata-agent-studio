# Round 001 · 新用户入门与配置

结论：**PASS**（核心 UI 路径完成；一项扩展恢复尝试未完成，见覆盖缺口）。

## 执行信息

- 体验者：AI 模拟用户，round-001 / onboarding；不是用户访谈。
- 请求模型：`gpt-6-luna` / `high`；分派工具接受。工具未返回服务端实际模型路由标识。
- 基线：`9c7c56481bcf52cb2c493e058f2b39e1e9f52b50`。
- 独立实例：`http://127.0.0.1:45769`，浏览器配置 `onboarding`，状态位于 `.strata/qa/round-001/onboarding/state`。
- 设置：Studio `overview.configured=false`；使用 local 后端和仓库内已提交资料。未读取 `key.property` 或个人 Studio 状态；未调用真实模型、Crossref 或外部资料服务。
- UI 脚本运行时浏览器控制台异常数为 0。空问题、模型未配置和已完成研究均保存了文本与截图收据。

## 操作与结果

| 步骤 | 预期 | 实际 |
| --- | --- | --- |
| 打开首页并查看工作区状态 | 能辨认研究入口、模型配置状态和本地策略 | 首页显示研究台、本地策略、`未配置模型`、70 个已索引文件及空运行列表。`overview` 与基线 HEAD 一致。 |
| 不填问题，点击“开始研究” | 阻止空问题并说明如何纠正 | 显示“请输入问题”，未创建运行。随后选用示例问题并成功完成本地研究，证明可从空输入提示继续操作。 |
| 选择 OpenAI，保持未配置状态并提交示例问题 | 明确提示缺少模型配置，并提供可行的本地替代路径 | UI 显示“模型未配置，可选择本地策略”；运行数仍为 1，未产生新的任务，也未调用模型。 |
| 按使用手册完成首次本地研究 | 研究完成，能查看结果、来源和执行轨迹 | 通过 UI 的“用提交历史核对项目的演进”示例和“开始研究”完成任务。详情页显示“已完成”、Git 第一父链结果、README / MIGRATION / replays.json 三项来源及执行轨迹。 |

## 证据

本地合成证据保存在忽略目录 `.strata/qa/round-001/onboarding/`：

- `01-home.png` / `01-home.txt`：首页状态。
- `02-empty-question.png` / `02-empty-question.txt`：空问题反馈。
- `08-openai-unconfigured-submit.png` / `08-openai-unconfigured-submit.txt`：无模型配置提示及提交后运行数未变。
- `06-run-detail.png` / `06-run-detail.txt`：已完成研究、结果、来源和轨迹。
- `baseline-errors.json`、`02-empty-question-errors.json`、`08-openai-unconfigured-submit-errors.json`、`06-run-detail-errors.json`：浏览器异常收据，均为空数组。

## Issue 查重与结论

在 `glimjoe/strata-agent-studio` 搜索开放 Issue，使用 onboarding / first-run / setup 及 model-config / local-backend / 未配置模型关键词；没有找到与本轮观察相同的具体问题。已知 #3 是总跟踪 Issue，不是该体验发现的具体缺陷。本轮没有证据支持新增缺陷或需求，因此没有创建 Issue。

## 覆盖缺口

- 未体验安装依赖、跨机器配置或真正配置密钥后的在线模型调用；这超出本轮本地模拟范围。
- 模型未配置提示出现后，尝试再次自动提交 local 任务时等待第二个已完成运行超时，未确认该次重复提交的结果。首次 local 核心路径本身已通过 UI 完成；此扩展恢复尝试不计为通过或缺陷。
- 当前结果是有限的模拟体验，不能代表真实用户访谈或未覆盖环境。
