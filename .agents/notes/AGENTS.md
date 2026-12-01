# 决策笔记约定

笔记记录当前实现背后的意图、约束和真实备选，不代替 [开发架构](../../docs/ARCHITECTURE.md) 或 [接口手册](../../docs/INTERFACES.md)。遵循已安装的 `write-notes-like-deepseek` 技能；本项目的可执行入口见下文。

补录既有实现时，直接使用 `implemented`，注明核对的代码提交和首次补录日期，不把补录日当作功能首次实现日。已有笔记继续持有原决定；没有可核实的历史备选时写明“无”，不从代码倒推历史取舍。验证入口与本轮实际执行结果分别记录。

## 目录与分类

路径为 `{lifecycle}/{class}/yyyy-mm-dd-topic.md`，文件名日期使用首次提出日。只有实际使用时才创建目录，不放空目录占位文件。

| lifecycle | 含义 |
| --- | --- |
| `proposed` | 尚未落地的方案 |
| `implemented` | 已落地、随代码同步维护的决定 |
| `rejected` | 被否决且仍有防重犯价值的方案 |
| `archived` | 参考价值降低的已完成记录，封存后只读 |

| class | 内容 |
| --- | --- |
| `feature` | 新能力和产品行为选择 |
| `bug-fix` | 缺陷修复和复盘补漏 |
| `simplification` | 只删不增、行为不变的简化 |
| `architecture` | 源码组织、模块边界和依赖 |
| `process` | 工具、校验、发布和协作流程 |
| `testing` | 测试策略和基建 |

不新增分类，不建总索引。检索示例（把关键词替换成当前模块或机制）：

```sh
rg --hidden --glob '!.agents/notes/archived/**' '关键词' .agents/notes/
```

## 文件格式与流转

前三行固定为标题、空行、状态，例如：

```markdown
# Agent Note: 标题

Status: proposed
```

- `proposed`：依次包含 `## Problem`、`## Proposal`、`## Alternatives considered`、`## Acceptance criteria`、`## Risks`。
- `implemented`：依次包含 `## Problem`、`## Decision`、`## Alternatives considered`、`## Consequences`；验证事实可放在 `## Verification`。
- `rejected`：保留原提案内容和备选，状态写成 `Status: rejected — 一句话原因`。没有防重犯价值的记录直接删除，不归档提案。

正文使用简体中文，固定字段和章节名沿用上述格式。没有真实备选时在备选节写“无”，不编造选项。笔记间引用使用相对 Markdown 链接。

落地时将文件移到 `implemented/<class>/`，保持首次提出日期，把 `Proposal` 改成现在时 `Decision`，把验收与风险整理进 `Consequences` 或 `Verification`，删除计划标题。

新建笔记前按关键词检查三个活跃状态中的同主题记录，并在新笔记中记录分类结果。事实变化原地同步，决定或理由翻转另开一篇。部分取代时双方保留并互链；完全吸收旧记录时，先转移独特理由、备选和验证缺口，再修复入站引用并删除或归档旧篇。

## 校验与归档

从项目根目录执行，需要 Node.js 22.6+，无需安装 npm 依赖：

```sh
npm run verify-notes
```

此入口依次检查目录／文件名／相对链接、状态／必备章节、归档头部／SHA-256 封印／只增不改。语义仍需人工核对：动机是否独立成立、备选是否真实、收益与代价是否齐全、验证是否可复现。

归档已完成的笔记时执行（用实际路径替换占位）：

```sh
npm run archive-agent-note -- .agents/notes/implemented/<class>/<文件名>.md --superseded-by .agents/notes/implemented/<class>/<新笔记>.md
npm run verify-notes
```

`--superseded-by` 可省略。工具移动文件、在 `Status: implemented` 下一行插入 `Archived: YYYY-MM-DD`、写入 `archived/manifest.json` 封印，并报告仍指向旧路径的活跃笔记。互链写进新笔记，归档文件和既有封印不得修改；按报告修复链接后再校验。

`.gitattributes` 固定笔记目录的换行为 LF。编辑器也应保留 LF，避免跨平台换行转换破坏归档封印。
