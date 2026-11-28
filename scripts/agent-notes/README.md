# 决策笔记工具来源

这里的五个 TypeScript 文件于 2026-11-28 从已安装的 [write-notes-like-deepseek](https://github.com/czm15053/write-notes-like-deepseek/tree/main/skills/write-notes-like-deepseek/scripts) 技能原样收录：

- `agent-note-tree.ts`：共享目录与分类规则。
- `verify-agent-note-tree.ts`：目录、文件名和笔记内的相对链接。
- `verify-agent-note-format.ts`：头部、状态和必备章节。
- `verify-archived-agent-notes.ts`：归档封印和只增不改检查。
- `archive-agent-note.ts`：归档移动、封印与入站引用报告。

本目录仅提供项目和 CI 的固定工具入口，技能继续使用开发者已有的安装。升级个人技能不会自动替换这些文件；更新工具时从同一版本同步相关文件，保留来源，并运行 `npm run verify-notes`。

上游脚本注释中的 `npx tsx` 是原始用法。本项目使用 Node.js 22.6+ 的 `--experimental-strip-types` 直接运行，无需 `tsx` 或其他 npm 依赖。请从项目根目录运行 npm 命令，默认笔记根为 `.agents/notes/`。

归档校验本地默认比较 `HEAD`；CI 通过 `AGENT_NOTE_ARCHIVE_BASE_REF` 指向 PR 基线或 push 前提交，避免只比较当前提交而漏掉既有封印变更。
