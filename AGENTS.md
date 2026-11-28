# Strata 项目协作规则

## 开始修改前

- 先读 [开发接手指南](docs/DEVELOPMENT.md)，按任务需要查阅 [架构](docs/ARCHITECTURE.md) 与 [接口](docs/INTERFACES.md)。
- 明确假设与可验证的完成条件；只修改当前任务需要的文件，保持既有风格。
- 修改非平凡行为、架构、跨文件契约、工具流程、测试策略或落盘／网络／配置格式时，使用已安装的 `write-notes-like-deepseek` 技能。

## 决策笔记

- 规则见 [.agents/notes/AGENTS.md](.agents/notes/AGENTS.md)。笔记正文使用简体中文。
- 动手前先检索 `.agents/notes/`，带 `--hidden` 并排除 `archived/`。已有决定仅更新事实；决定或理由翻转时新建笔记并互链。
- 新方案先放 `proposed/`；实现后同批转为 `implemented/`，使用现在时说明实际决定。代码与笔记同次提交。
- 新建笔记时，当场检查同主题的 proposed、implemented、rejected 记录，处理重叠与过时方案。
- 备选方案只写真实考虑过的选项，先写最强理由，再说明为什么不用；后果同时写收益与代价。
- 样式、排版、无歧义重命名、不改行为的依赖补丁及常规局部 CRUD 等机械改动不立笔记。
- 不建立 `INDEX.md`，目录按需创建；归档使用工具封存，不手动改写归档内容或已有哈希。

## 验证与交付

- 新建或修改笔记后，从项目根目录运行 `npm run verify-notes`。校验需要 Node.js 22.6+，无需 `npm install`。
- 业务改动按 [最小复验表](docs/DEVELOPMENT.md#4-开始修改与回归) 执行相关检查。
- 提交前运行 `git diff --check`，核对改动范围，并说明实际验证结果与尚未验证的部分。

## 多代理体验与改进

- 用户要求运行一轮体验／改进时，遵循 [多代理工作流](docs/AGENT_WORKFLOW.md)；项目的 [.agents/pstack/config.md](.agents/pstack/config.md) 优先于上游技能引用的全局配置。
- 五个体验角色使用 `gpt-6-luna`，Issue 审核与独立验收各用新的 `gpt-6.1-terra`，实现使用 `gpt-6.2-sol`，本轮均为 high。以实际工具接受的模型路由记录为准，不用角色名称代替模型证据。
- 主代理统一调度，最多三个子代理同时运行；子代理不再分派。体验者使用独立浏览器、端口和状态目录，只操作合成资料，不读取个人密钥和日常工作区。
- 所有发现先查重并关联 GitHub Issue；采纳项必须有验收标准，实现与验收由不同代理执行。
- 所有交付改动都关联 Issue、适用检查与文档记录。行为变化同步相应使用／开发文档，非平凡决定同步 Agent Notes；机械改动也记入本轮报告。
