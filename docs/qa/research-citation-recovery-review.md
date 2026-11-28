# 研究、引用查证与中断恢复定向体验

日期：2026-11-28（Asia/Shanghai）。结论：范围内通过，没有证据充分且建议单列的改进候选，本次到此结束，不进入实现。

## 范围

应用源码固定为 `25dba7a61fa68a82357d87fe48a346cf721d6c96`，工作分支为 `codex/research-citation-review`。按[轻量协作流程](../AGENT_WORKFLOW.md)，一个 Luna 体验完整 UI 路径，一个 Terra 独立实跑重要恢复路径并核对观察。默认仅此一份主报告，原始材料保存在忽略目录 `.strata/qa/research-citation-recovery/`。

角色请求分别为 `gpt-6-luna` / `high` 和 `gpt-6.1-terra` / `high`，工具未提供服务端实际模型 ID。应用只使用 local 和合成资料，`configured=false`，不开启 web 或实时数据。没有读取个人密钥或日常状态，也没有操作日常服务。

## 实际结果

| 路径 | 实际证据 | 结果 |
| --- | --- | --- |
| UI 提交研究 | 运行 `a43a2b3b6a194a4dab7aec7275cc30ca` 完成，问题为合成发布审批规则；资料仓库 HEAD 为 `9110f658f3b2acf3575a7cc0251ce62de9dc372d` | PASS |
| 引用查证 | UI 打开 `D248eb538121e77f`，弹窗显示完整 POLICY.md 原文、来源 ID 和该资料 HEAD 的 Git URI；两位 reviewer 和 release captain 的规则有直接原文支持 | PASS |
| 导出 | UI 导出 Markdown 返回 200，正文与引用清单保留同一来源 ID | PASS |
| UI 中断恢复 | 运行 `92e085c2de6a4c15ae32d02a50e338d8` 在检索结果持久化后、commit_history 结果前受控 SIGKILL；无注入重启为 interrupted，再从 UI 恢复至 completed | PASS |
| 恢复后查证 | 同 ID、request、资料 HEAD 和中断前事件前缀保留；search_sources 实际命中检查点；再次打开 POLICY.md 引用并导出，内容与固定提交对应 | PASS |
| Terra 独立恢复 | 另起状态运行 `f5939f820aa841fa8cf6f3d78c8c0fb6`，资料 HEAD 为 `05c2779296da9ebcea8ce6356b9bdf3306640313`；经 SIGKILL、重启和人工恢复后完成，实际命中持久化的 search_sources 检查点 `2954279468` | PASS |

上述两个资料 SHA 是合成仓库提交，不是应用源码 SHA。受控注入只用于使研究停在可观察时点，不代表自然故障已经复现。Luna 从界面操作研究、引用和恢复；Terra 的独立恢复通过 HTTP 接口完成，没有重复整条 UI 路径。实现合同见[使用手册](../USER_GUIDE.md#运行取消恢复与追问)与[接口手册](../INTERFACES.md)。

## 观察与取舍

- local 结果存在不回答审批问题的指南摘录。核心政策来源仍能直接核对，手册也明确本地按排序摘录；本次没有足够收益证据支持单列增强，更不视为数据丢失或研究失败。该观察不作为已知 [#7](https://github.com/glimjoe/strata-agent-studio/issues/7) 的重复证明。
- 服务启动把任务改为 interrupted，但恢复完成后的持久事件未直接保存恢复前状态。Terra 只读核对同一收据确认该现象；它不违反 [#8](https://github.com/glimjoe/strata-agent-studio/issues/8) 已实现的恢复开始与检查点合同。本次未观察到事后追查或重复诊断的具体负担，留作观察，不单列候选、不要求实现。

Luna 有两次未命中受控点的准备尝试：注入器导入路径不完整，以及请求未显式触发预定工具。Terra 的控制器也曾遇到启动身份读取竞态及选择多个 SQLite 文件的问题。这些没有计为产品失败；有效恢复结论只使用已确认 running、持久进度和自有进程身份后的中断记录。

## 证据与边界

Luna 的首次 UI 与导出材料位于 `luna/attempt-001/`；有效 UI 恢复的 `pre-kill.json`、`restart.json`、`resume-ui-receipt.json`、`verification.json`、来源截图和 `resumed-export.md` 位于 `luna/attempt-002/`。Terra 的独立过程位于 `terra/receipts.jsonl` 和 `terra/export.md`。角色已清理各自 Studio 与 Chrome，原始材料保留本地，不将本机路径作为公开证据链接。

本次不覆盖在线模型回答质量、学术检索、真实外部网络故障、全部中断时点或完整测试套件。未修改产品、测试或配置，未新增 Issue、回归工具或实现阶段。文档收尾仅核对现有收据、链接与差异，不继续探索其他场景。
