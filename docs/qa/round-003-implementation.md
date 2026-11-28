# 第三轮文档整合

体验基线为 `cb359947d1af950d006e018e54615a33b47f0f0a`，交接提交为 `657e64afa8d969204b178195129e32e93d5302c9`。实现者请求 `gpt-6.2-sol` 和 `high`，工具未返回服务端实际模型 ID。安装与恢复两项定向验证通过，审核未确认产品缺陷或需求。本轮交付为文档与决策笔记，关联 [总跟踪 #3](https://github.com/glimjoe/strata-agent-studio/issues/3) 和 [必要性审核](round-003-triage.md)。

## 交付内容

- 验收记录增加第三轮安装和进程中断的实测范围与结果。见 [验收记录](../ACCEPTANCE.md#2026-11-28-第三轮安装与中断恢复)。
- 测试指南增加四个真实 SDK 的扩展用例结果和进程中断实跑记录。见 [发现问题与记录证据](../TESTING.md#发现问题与记录证据)。
- 流程评价补记两场景定向验证，决策笔记转为 `implemented`。见 [流程评价](pstack-workflow-assessment.md#第三轮补充证据) 和 [安装与中断验证决策](../../.agents/notes/implemented/testing/2026-11-28-installation-and-interruption-review.md)。

## 实测与证据边界

安装使用新源码副本和三个新虚拟环境，复用已有 WSL2 和 pip 缓存。主环境和 AgentScope 的原安装 shell 退出码未留存，有成功安装日志和后续校验。AgentScope 使用项目安装器。Python 3.12 `venv` 拒绝了预置 CAMEL 子目录链接，开发指南描述的是 `.strata-envs` 父目录链接。CAMEL 最终在 Linux `/tmp` 新建环境，按安装器依赖声明和 WSL 快照手工安装后链接。

三套 `pip check` 通过。`test_research_extras.py` 7 项通过、无跳过，退出码为 0，四个真实 SDK 均运行 local 任务。Studio overview 的 `configured=false` 与固定 HEAD 均已核对，local 研究 `4d626b1eb4234a30917df772fb8ed1fd` 已完成并返回四条引文。`setup.log` 是事后的环境核对，所列 clone 命令为文字记录。CAMEL 失败日志来自成功后的同版本复现。首次后台启动包装失败的原因未完全定位。见 [安装记录](round-003-installation.md)。

真实 CPU 训练写入进度后收到 `SIGTERM`。复用同一状态重启时，任务保留 ID、request 和固定 HEAD，并变为 `interrupted`。人工恢复以 `from_start` 重新训练至 `completed`，权重可用于 `predict`。首次预测的 3 秒客户端超时原因仍未确定，延长预算后的复跑成功。

研究在真实 `search_sources` 检查点落盘后、`commit_history` 执行前受控阻塞，收到 `SIGKILL` 后重启无注入服务。人工恢复复用 `search_sources`，实际执行 `commit_history` 后完成。隔离状态的 10 个 SQLite 数据库通过 `PRAGMA integrity_check`。审核者在独立状态中复跑真实训练 `SIGTERM` 和恢复，并核对研究收据与 SQLite。体验和审核服务均已清理，主代理于 08:34:02 UTC 按本轮 `--state` 前缀核对，无剩余 Studio 进程。见 [恢复记录](round-003-recovery.md) 和 [必要性审核](round-003-triage.md)。

本轮覆盖上述安装路径及两种中断时点。范围外包括全新操作系统、CAMEL 安装器在普通目录的完整路径、全量 unittest、浏览器、在线模型、旅行及评测恢复、跨设备迁移、自然崩溃频率、其他中断时点和外部副作用的单次执行保证。原始合成证据存于本地忽略目录 `.strata/qa/round-003/`。

## 交付检查

- `npm run verify-notes` 通过，核对 12 篇笔记的目录、链接和格式，以及归档封印。
- `git diff --check` 和 `git diff --cached --check` 通过。另查 5 个 Markdown 文件的 54 个本地链接及其锚点，均能定位。
- 与冻结基线比较累计文件变更，确认交付范围限于文档和决策笔记。应用、测试、脚本和依赖与第二轮已验收提交 `67ef3abaec81e1c6b9b20b497c8ff7abd60c543d` 一致。

新 Terra 的独立验收记录由验收者单独提交。轮次交接见 [第三轮总报告](round-003.md)。
