# Agent Note: 知识索引保留长行全部正文

Status: implemented

## Problem

上传和 Git 索引共享文本切片器，旧实现丢弃每行超过 1800 字符的部分。来源记录行范围，同一行的相同文本若分段后只靠来源与正文生成 ID，SQLite 会用后段覆盖前段。[Issue #1](https://github.com/glimjoe/strata-agent-studio/issues/1)

## Decision

切片器延续短行的分组规则，将超长行分成最多 1800 字符的片段。若切点落在词内且此前有词边界，使用离上限最近的边界。各片段沿用原始行号，后续片段将行内偏移加入 ID。Git 索引格式为 3，Studio 启动时重建格式过期的当前提交索引。

## Related notes audit

[WSL2 运行验收](../process/2026-11-28-wsl-runtime-and-verification.md) 记录首次发现的环境并指向本决定。[检索响应顺序](2026-11-28-latest-knowledge-search.md) 处理浏览器响应竞态。[多代理流程记录](../process/2026-11-28-pstack-feedback-workflow.md)管理本轮交付。这两项与切片决定无重叠，活跃笔记没有同主题旧方案。

[知识与记忆基线](../architecture/2026-12-01-knowledge-and-memory.md)补录资料分区、混合检索和上下文预算；长行切片、ID 与索引升级理由继续由本篇维护。

## Alternatives considered

- 将超长行整行保存可以维持一行一个切片的 ID 和来源规则。引用和上下文会按片段前缀取摘录，尾部命中容易落在摘录之外，因此保留 1800 字符切片上限。
- 将行内序号放进来源字符串能直接区分片段。现有来源语法承载 GitHub 行号链接，因此使用行内偏移区分 ID，沿用现有来源语法。

## Consequences

上传与 Git 索引可检索长行尾部，同一行的重复内容各自入库。长行较多的语料会增加片段数量，旧 Git 工作区首次启动需重建当前提交的索引。历史上传的尾部须从原始正文按同一标题重新导入。既存研究报告仍读取完成时保存的证据副本。

## Verification

`test_studio.py` 覆盖 1800／1801 字符、混合长短行、边界词、重复片段持久化、合成 Git 提交的来源行号及同提交 v2 索引的启动重建。Studio 浏览器验收通过真实导入和查询命中长行尾部。
