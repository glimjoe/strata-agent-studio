# 第二轮体验记录：开发接手与复现

结果：**PASS**（完成指定路径；未发现有证据支持的新需求或缺陷候选）。本角色报告关联本轮总跟踪 [Issue #3](https://github.com/glimjoe/strata-agent-studio/issues/3)，没有创建独立 Issue。

## 基线与路由

- 角色：开发接手与复现。
- 基线：`5b48fcd773c46979dd3ec14a5c2cc4509e997d39`；分支：`codex/pstack-round-002`。
- 实例：隔离场景 `handoff`，`http://127.0.0.1:39569`，backend 为 local。
- 模型请求：`gpt-6-luna` / `high`。工具接受显式请求参数，但未返回服务端实际模型 ID，因此不能据此核实底层实际模型路由。
- 环境：已预装 Ubuntu 24.04 / WSL2、Python 3.12.3、Git 2.43.0、Node.js 24.19.0 和 Chrome for Testing。未读取密钥文件或日常状态；未调用在线模型、学术服务或实时资料。

## 阅读与操作覆盖

先阅读 README、开发接手指南、配置参考、测试指南和 Studio 使用手册，再看架构映射。手册将完整 Studio 的主环境与 AgentScope/CAMEL 独立环境、额外 A2A 客户端分开；平台页说明原生 Windows 的 `fcntl` 与 Git selector 限制，要求 Windows 使用 WSL2；测试指南说明哪些入口使用合成仓库、哪些依赖真实 SDK，以及 CI 不覆盖的在线和隔离框架路径。开发指南还给出 WSL2 的 Python 3.12 环境快照和已验收记录。

1. **Studio local 路径**：在研究台选 ReAct、本地策略、不启用学术检索，提交问题“在 docs/DEVELOPMENT.md 中，Studio 首次验收后如何定位并恢复某个研究任务？”。运行 `5cb49237f98e48b2999a510cc480f291` 返回 `completed`，请求记录 `backend=local`、固定 HEAD `5b48fcd773c46979dd3ec14a5c2cc4509e997d39`。详情页按最近运行卡片打开后，可查看事件、结果和来源。事件为 `run.started` → `search_sources` 调用/返回 → `context.packed` → `draft.created` → `run.completed`。结果来源含稳定 ID、Git SHA、路径和行号；`docs/DEVELOPMENT.md` 的来源可定位到 `L1–46`。
2. **独立 Git CLI 最小验收**：`python3 strata.py --help` 列出 `demo`、`serve`、`ask`、`resume`、`report`、`verify`、`eval`；`python3 strata.py eval` 使用合成仓库并通过 4/4 案例。环境核对输出 Python 3.12.3、Git 2.43.0、非浅克隆 `false`。
3. **运行到代码入口**：架构页按浏览器、HTTP/Service、Research、数据库列出责任边界；研究入口对应 `strata/studio/http.py`、`strata/studio/service.py`、`strata/studio/research.py`、`strata/studio/db.py`。手册可从 CLI 和 Studio 分别引向独立 Git 调查指南与 Studio 使用手册；没有找到需要额外猜测的模块归属。

本机预装依赖与 ACCEPTANCE.md 中记录的 WSL2 完整验收一致，但本轮没有新建机器或空环境，不把以上运行当成干净安装验证。AgentScope/CAMEL 的安装与存在性、真实模型账户、跨物理设备迁移均未在本场景重新验证；相应能力和边界在配置、测试、验收与迁移文档中有说明。

## 发现与候选

**没有需求或缺陷候选。** 现有文档已经提供所需的启动/参数入口、当前环境和平台边界、可运行的无密钥验收路径，并说明测试跳过与环境依赖的含义；实际 Studio 任务也能由 ID 读回事件和引文来源。架构文档将这条路径映射到实际代码模块。没有证据表明重复手工步骤或诊断缺口值得形成新的 Issue，也没有为凑数量提出 Docker、云部署或额外检查器。

运行中第一次用 harness 的 `clickText` 传入完整问题文本时，辅助器报“Missing control”，因为运行卡片按钮还包含状态文字。随后检查了同页 DOM，并通过卡片的实际按钮打开详情，成功查看事件和来源。该差异在评审辅助器的精确文本选择器，不是产品操作失败，未记为应用缺陷。

## 原始证据

证据仅在忽略目录 `.strata/qa/round-002/handoff/`：

- `handoff-receipt.json`：基线、运行请求、完成状态、事件摘要、来源 ID 与路径。
- `handoff-final-detail.{png,txt}`、`handoff-run-open.{png,txt}`：任务详情页、事件和引文来源。
- `handoff-initial.{png,txt}`、`handoff-research-result.{png,txt}`：隔离实例首页与提交研究后的列表。
- `cli-eval.txt`：CLI 帮助、4/4 `eval` 和环境信息。
- `exercise.mjs`：通过指定 `handoff` 浏览器配置读取隔离服务并保存收据的复现脚本。

本次未修改应用、测试、配置、用户手册或决策笔记；没有新建 Issue；没有运行安装、卸载或清理全局环境的操作。
