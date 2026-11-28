# 第三轮必要性审核

日期：2026-11-28。基线 `cb359947d1af950d006e018e54615a33b47f0f0a`，分支 `codex/pstack-round-003`。本报告关联总跟踪 [#3](https://github.com/glimjoe/strata-agent-studio/issues/3)。审核请求路由 `gpt-6.1-terra` / `high`；没有服务端实际模型 ID 的独立回执。

## 恢复证据核对

查阅恢复报告及 `.strata/qa/round-003/recovery/receipts.jsonl`，对照原始 SQLite 内容和事件。研究任务 `ec28a967b080498a9dd9996111572999` 在中断前完成 `search_sources` 并保存四条来源，随后在 `commit_history` 执行前受控阻塞。重启后同 ID、request 和固定 HEAD 保持，恢复时 `checkpoint.replay` 的 key `dd4195424f` 对应 SQLite 中该任务的来源结果；重放后的来源与中断前一致。被阻塞的 `commit_history` 在恢复后执行，不是复用。该 SIGKILL 是受控实验，不能推断自然崩溃频率或外部请求恰好执行一次。

训练任务 `a42e4a1a2e804d93951ac1918c3c9130` 与 `5c1bebdacfd44519a7d1b6c9ff1dd449` 在真实进度后 SIGTERM，同一状态重启后标记 `interrupted`，原 ID、request 和固定 HEAD 保持；恢复事件为 `from_start`，最终完成并保存权重。首次预测客户端 3 秒超时原因未定位，后续延长预算预测成功；证据不足以将首个超时归为产品故障或特定依赖。

独立复验另用自己的状态与自动端口，未注入训练代码。任务 `cda82ee9a72d4d31aae101929504863c` 持久化 SFT step 1 且为 `running` 后，核验 PID、PGID、cwd、argv 和 state，向自己的进程组发送 SIGTERM，退出码 -15。复用状态重启得到 `interrupted`，同 ID、完整 request 和 HEAD 保持；恢复事件标为 `from_start`，再次出现 SFT step 1，最终 `completed` 且权重存在。重启服务也核验身份后清理。方法和原始收据保存在 `.strata/qa/round-003/triage/`；收据末尾的控制器固定文本误称两个场景，实际只运行独立训练场景，以上逐项收据为准。

## 查重与处置

已查询仓库 Issue 列表。[#8](https://github.com/glimjoe/strata-agent-studio/issues/8) 已覆盖恢复尝试边界和重放方式；本轮未发现其合同的新违例。控制器的 queued 断言与 localhost 代理问题属于验证器问题。首次预测超时证据不足，暂不建立产品缺陷。

本轮不采纳新增进程中断回归工具：独立实跑证明该路径本次可复核，但一次验证和临时控制器的问题尚不足以证明长期维护该工具的收益；保留原始脚本和收据供后续需要时评估。当前无需 Sol 修改应用或测试。若后续出现可复现障碍，应先查重、给出独立证据与可观察验收标准再交实现。

## 安装审核

已核对[安装报告](round-003-installation.md)与原始响应、安装日志和测试脚本。源码为冻结提交的新副本，主环境是新建虚拟环境；复用了 WSL 系统与 pip 缓存，不等于新操作系统验证。独立执行主环境 `pip check` 得到 `No broken requirements found.`。直启服务的 overview 为 `configured=false` 和固定 HEAD；local 研究 `4d626b1eb4234a30917df772fb8ed1fd` 返回 completed、正文及四条引文。首次后台包装未启动服务、就绪超时，后续直启成功；两次尝试分开记录，现有证据不足以归因于应用。

安装报告区分了后补证据：`setup.log` 是事后环境核对，clone 命令是文字记录；CAMEL 子链接失败日志是成功安装后的再次复现。主环境与 AgentScope 原安装 shell 退出码未保留，成功安装日志、独立依赖检查及后续运行共同支持本次结果。

AgentScope 使用安装器；CAMEL 最终在新的 Linux 虚拟环境按安装器的依赖声明与快照手工安装后链接。预先将 CAMEL 子目录设为符号链接的尝试被 Python venv 拒绝，该布局不是开发指南承诺的父目录链接方式，不视为产品缺陷，也不记作安装器直接成功。`test-research-extras.log` 和退出码显示 7 项通过、无跳过；阅读测试源码确认四框架分别提交 local 任务并检查完成状态、引文和 `framework.completed`，因此结论基于执行而非菜单存在。未验证全新操作系统、在线模型、浏览器、全量套件和 CAMEL 安装器在普通非链接目录的完整路径。

## 交接

Sol 仅需整合本轮报告和相关验证事实，关联 #3；没有采纳的应用或测试改动，没有新增功能 Issue。未覆盖旅行及评测恢复、跨设备迁移、在线模型、外部请求成功但检查点尚未保存时的中断和自然故障频率。独立验收应核对最终文档、证据与范围表述；无需声称验证了未执行的场景。
