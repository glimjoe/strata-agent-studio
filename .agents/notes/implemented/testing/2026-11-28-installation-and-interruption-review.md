# Agent Note: 用两项定向验证检查安装与中断恢复

Status: implemented

## Problem

前两轮使用预装依赖和已有 WSL 操作系统。恢复验收覆盖取消后恢复，缺少进程被终止后的持久状态与后续执行证据。两项缺口需要新的安装环境和运行中断时点，既有成功路径无法提供这些证据。

## Decision

第三轮以同一冻结提交为基线，由两个独立 Luna 分别验证新源码和新虚拟环境的安装，以及隔离服务终止后在同一状态重启的恢复。新的 Terra 核对原始证据及问题必要性，Sol 整合采纳项，另一个新的 Terra 独立验收该交付。没有可采纳的产品问题时，交付定向验证的结果与文档。

安装记录注明系统、Python、依赖源、缓存、安装命令和首次 local 研究结果。中断验证在任务实际开始后发信号，核对 ID、输入、固定 HEAD、持久事件、终态和检查点。进程中断限于专属服务与合成状态。候选先查重，记录适用的证据和验收标准。本轮工作关联 [总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3)。

## Related notes audit

检索 proposed、implemented、rejected 的安装、恢复和评审主题。[多代理流程](../../implemented/process/2026-11-28-pstack-feedback-workflow.md) 记录角色与交接约定，本篇补充第三轮的两项定向验证。[五视角评审](2026-11-28-perspective-led-requirement-review.md) 记录第二轮方法和证据。[恢复事件](../../implemented/feature/2026-11-28-visible-resume-attempts.md) 记录应用恢复语义，本轮验证进程中断时的实际表现。[WSL 运行](../../implemented/process/2026-11-28-wsl-runtime-and-verification.md) 记录既有环境，第三轮的新环境另有安装证据。

## Alternatives considered

- 五个完整视角能探索更多功能。集中验证两个已知缺口时，另三个视角会重复此前的路径，故本轮用两个体验者。
- 复用既有虚拟环境可缩短启动时间，但绕过新环境的依赖解析和安装步骤，故使用新虚拟环境并记录缓存使用。
- 新建操作系统或容器可加强系统隔离。本轮要验证新源码与新 Python 环境，使用现有 WSL 即可执行这些步骤。全新系统及系统组件安装留在本轮覆盖范围之外。

## Consequences

两项定向验证为安装和中断恢复提供可核对的结果。新环境的依赖解析受包源、网络和缓存影响，现有 WSL 限定了系统覆盖。受控中断依赖准确的状态与事件观察，结果限于实测时点，不能用于估计自然故障频率或判断外部副作用的单次执行保证。临时验证脚本和原始收据保留在本地。审核未确认需要修改的产品行为，也未采纳新回归工具。

## Verification

新源码和新虚拟环境完成三套 `pip check`、首次 local 研究及四个真实 SDK 的 7 项扩展测试。主环境与 AgentScope 有安装成功日志和后续校验，原 shell 退出码未留存。CAMEL 使用手工新建并链接的环境。见 [安装记录](../../../../docs/qa/round-003-installation.md)。

真实训练 `SIGTERM` 后从头训练完成，受控研究 `SIGKILL` 后复用实际落盘的 `search_sources` 检查点并执行剩余步骤。审核者另起状态复验训练中断，并核对安装与研究收据。见 [恢复记录](../../../../docs/qa/round-003-recovery.md) 和 [必要性审核](../../../../docs/qa/round-003-triage.md)。

Sol 交付提交为 `522dbd4d53caeb07861b6b6e13b0972a20aa5793`，只变更文档和笔记。新的 Terra 独立检出该提交，实际通过三套依赖检查、本地研究及训练 SIGKILL 后的恢复与预测。SDK 初次额外独立复跑被自动审批拒绝，当时只核对原 Luna 日志和源码；后续在新受限命令正常审批后补齐，原七项全部通过且无跳过，见[隔离复验方法](2026-11-28-isolated-local-sdk-verification.md)。原拒绝保留为历史事实。

原收尾有 12 篇笔记通过门禁；SDK 补验后共 13 篇。文档与实际执行边界见 [文档整合](../../../../docs/qa/round-003-implementation.md)、[独立验收](../../../../docs/qa/round-003-acceptance.md) 和 [第三轮总报告](../../../../docs/qa/round-003.md)。
