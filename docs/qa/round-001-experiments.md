# 第一轮体验：训练、评测、协议与移动宽度

日期：2026-11-28（Asia/Shanghai）。结果：ISSUES。

补充核对（同日）：保留的 `protocol-mcp.txt` 实际包含完整 MCP 成功结果；原脚本在固定等待和额外 POST 之后才保存快照，10 秒瞬间的控制台正文没有独立收据。下文保留最初体验记录，但该快照不能证明持续占位或卡死。后续证据、更正及收窄后的可靠性修复见 [#5 补充排查](mcp-issue-005-followup.md)。

## 模型与环境

- 角色：AI 模拟用户 `user-explorer`，请求模型 `gpt-6-luna` / `high`。任务分派工具回执接受了任务，但没有返回服务端实际模型标识；不能据此核验底层实际路由。
- 基线：`9c7c56481bcf52cb2c493e058f2b39e1e9f52b50`，分支 `codex/pstack-round-001`。
- 服务：隔离 Studio `http://127.0.0.1:37053`，状态目录 `.strata/qa/round-001/experiments/state`。只使用合成工作区；未读取密钥或日常资料，未调用在线模型或第三方数据。
- 实际操作先从用户指南和 UI 开始；通过独立 Chrome 操作训练、评测和协议页面，必要时用同源只读 API 读取任务结果及导出响应。

## 结果

| 区域 | 操作与观察 | 结果 |
| --- | --- | --- |
| CPU 训练 | 在“训练与评测”页保留默认种子 17，点击“运行 SFT → GRPO”。任务以 local 后端在固定 HEAD 完成；留出集 24 项，初始 0/24、SFT 14/24、GRPO 16/24。 | PASS。完成任务与留出集结果可读。检查点 `ec36bc4fd9764dac910d4b80c7b55107.pt`，参数 10,438。 |
| 预测与注意力 | 用训练页所示输入 `please inspect commit then act` 请求检查点预测。 | PASS。预测动作 `git → verify`；返回 tokens `please, inspect, commit, then, act, <start>` 和 6×6 注意力矩阵。 |
| 本地评测 | 在同页选择默认“本地策略”，点击“启动评测”。 | PASS。local v1 完成 8/8，p95 262.2 ms；覆盖工作流、工具参数、检索、记忆/上下文与 Git 固定 HEAD。 |
| A2A 与 ANP | 打开“协议中心”，点“查看 Agent Card”和“发现服务”。 | PASS。页面显示 A2A v0.3 JSON-RPC Agent Card（声明不支持 streaming/push）；ANP 返回研究和旅行两个本地描述及其 JSON-RPC 接口。 |
| 导出定义 | 协议中心显示 n8n 与 OpenAPI 下载入口；读取对应同源导出响应。 | PASS。`/integrations/openapi.json` 与 `/integrations/n8n.json` 均返回 200、`application/json`，分别为 909 和 797 字节。未在外部客户端导入。 |
| MCP | 在协议中心点击“连接并调用”，等待 10 秒。 | ISSUE #5。响应区仍显示通用占位文案。隔离服务日志记录了 `ListToolsRequest`、`ListResourcesRequest`、`ListPromptsRequest` 和 `CallToolRequest` 的处理，但没有观察到完成结果或 UI 输出；目前不能区分 probe 未返回与 UI 未渲染。 |
| 390px 移动宽度 | 在 390×844 模拟视口检查协议页和训练页布局与主操作。 | PASS（有界）。document/body 宽度均为 390，无页面级横向溢出；训练和协议主要操作在视口内。导航为内部横向滚动区（clientWidth 366、scrollWidth 613、overflow-x auto），滚动到末尾可见“训练与评测”和“协议中心”。没有实际触屏滑动/键盘操作验证。 |

## Issue 与证据

- [#5 MCP probe leaves protocol response area on placeholder](https://github.com/glimjoe/strata-agent-studio/issues/5)：复现和验收标准已包含在 Issue。此前检索了本仓库 open issues 中 MCP/协议中心、移动导航、训练/评测词组，没有发现重复项。
- 原始浏览器截图、页面文字和异常记录位于被忽略目录 `.strata/qa/round-001/experiments/`，包括 `training-result.png/.txt`、`eval-result.png/.txt`、`protocol-a2a.png/.txt`、`protocol-anp.png/.txt`、`protocol-mcp.png/.txt`、`protocol-mobile.png/.txt` 和 `training-mobile.png/.txt`。服务日志为 `server.log`。这些本机文件没有作为公开链接附到 Issue。
- 页面异常记录 `protocol-mcp-errors.json` 为空；这不证明 MCP 操作成功，只表示浏览器没有捕获到未处理 JS 异常。

## 覆盖缺口

- 训练只运行一次、单一种子和一个预测输入；未验证跨种子稳定性或权重迁移。
- 评测仅覆盖本地 8 项；未运行 OpenAI 评测、BFCL 官方题库、GAIA 粘贴评分或双向盲评。
- A2A 只核对 Agent Card，未发送研究任务或用独立 SDK 验收；n8n/OpenAPI 未导入第三方客户端。移动导航仅检查滚动容器状态，没有手势/键盘可访问性测试。
- MCP 结果未能在页面观察到，作为 Issue 跟踪，不计为通过。

## 本角色范围

只新增本报告和隔离 QA 脚本/证据；未修改应用、测试、运行配置或其他角色报告，未提交、推送或切换分支。
