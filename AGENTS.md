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
