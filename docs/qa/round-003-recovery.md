# 第三轮定向验证：Studio 进程中断与恢复

- 日期：2026-11-28（Asia/Shanghai）
- 结果：PASS
- 基线：`cb359947d1af950d006e018e54615a33b47f0f0a`
- 分支：`codex/pstack-round-003`

## 环境与范围

- Ubuntu-24.04 / WSL2，Python 3.12.3，使用 `/mnt/d/knowledgeBase/strada/.venv/bin/python`。
- 每个场景使用独立 `.strata/qa/round-003/recovery/<场景>/state`，Studio 使用 `--port 0`。启动器从各自 PID 的 socket fd inode 读取实际监听端口，并用 HTTP overview 作为 ready 信号。
- 启动环境显式设置 `OPENAI_API_KEY=""`，`--key-file` 指向该场景 state 内不存在的 `absent-key.property`。每次 ready 与重启后 overview 均为 `configured=false`，HEAD 与固定基线相同；overview 记录 `gpt-6.1-terra` / `high`。
- 本次请求角色的路由声明为 `gpt-6-luna` / `high`；未取得能证明本代理实际底层模型 ID 的运行时回执，实际 ID 记为未知。overview 中的模型配置不代表代理路由证据。
- 真实训练中断路径未注入代码。研究场景仅在首个 `commit_history` 的 `Registry.call` 入口受控阻塞；此前真实 `search_sources` 已返回并落盘检查点。重启后使用未注入环境执行真实 local 恢复逻辑。
- 原始收据、服务日志、完整运行记录、控制器和受控 hook 保存在被忽略的 `.strata/qa/round-003/recovery/`。

## 训练：SIGTERM 后人工恢复

任务 ID：`5c1bebdacfd44519a7d1b6c9ff1dd449`。请求为 local CPU SFT → GRPO，seed 17，问题 `isolated CPU training interruption`，固定 HEAD 为基线。

真实训练在 `running` 时持久化 `train.metric`（SFT step 1）。发信号前重新读取并核对 PID、命令行、cwd、`--state` 和 PGID；目标是本场景新会话中的 PID/PGID `68764`。发送 `SIGTERM` 后退出码为 `-15`。源码没有对此信号注册优雅关闭处理器，因此本记录称为 SIGTERM 终止，不称为优雅关闭。

同一 state 重启后，服务启动将原任务标为 `interrupted`，保留相同 ID、request、固定 HEAD 和已有事件。显式 POST 恢复原 ID 后，轨迹追加 `run.resumed`，数据为 `{"kind":"training","replay":"from_start"}`。任务重新运行完整 SFT 与 GRPO 并到达 `completed`，产出同 ID 权重文件。重启服务后调用该 ID 的 `predict` 接口成功，输入 `please inspect commit then act` 返回动作 `git`、`verify` 及注意力矩阵。

## 研究：SIGKILL 后人工恢复

任务 ID：`ec28a967b080498a9dd9996111572999`。请求为 local ReAct，问题 `查找本仓库的 Git 提交证据并核对 HEAD`，固定 HEAD 为基线。

本场景的受控 hook 在真实 `Registry.call(commit_history)` 执行前阻塞。信号前通过 HTTP 读到状态 `running`，且数据库事件已依序持久化：`run.started`、`tool.call(search_sources)`、`tool.result(search_sources)`、`tool.call(commit_history)`。因此阻塞中的 `commit_history` 没有结果，也不能算作检查点复用。再次核对 PID、命令行、cwd、`--state`、PGID 后，对本场景 PID/PGID `69475` 发送 `SIGKILL`，退出码 `-9`。

在同一 state、无受控 hook 的服务重启后，原 ID 自动变为 `interrupted`，request、HEAD 与上述事件均保留。人工恢复后达到 `completed`，结果含回答和 4 条引用。恢复事件顺序为 `run.resumed`、`run.started`、`tool.call(search_sources)`、`checkpoint.replay`、`tool.result(search_sources)`、`tool.call(commit_history)`、`tool.result(commit_history)`、`context.packed`、`draft.created`、`run.completed`。唯一 `checkpoint.replay` 位于 `研究员:search_sources`，key `dd4195424f`；它对应中断前已完成并落盘的 search_sources 步骤。被阻塞的 commit_history 在恢复后由真实 local 工具重新执行，未被报告为复用。

对已完成的研究任务再次调用恢复接口，返回仍为 `completed`；事件数保持 14，没有新增 `run.resumed`。

## 结果与范围

- 两种操作系统信号路径均达到文档合同：进程退出后重启自动标记 `interrupted`；人工恢复沿用原 ID、request 和固定 HEAD；训练从头重训，研究仅复用实际命中的已完成步骤。
- 同一轮隔离状态内 10 个 SQLite 数据库的 `PRAGMA integrity_check` 均返回 `ok`。训练检查点预测读取成功。
- 所有被终止服务均在目标前再次核对进程身份；最终只终止本轮服务。未改应用、测试或其他既有文档，未触碰日常状态或 8765 服务。
- 控制器问题均保留在原始证据中：初次训练轮询未等待瞬时 `queued` 状态，后来确认其任务已完成；研究初次控制器 HTTP 请求受 WSL 代理环境影响而未能访问 localhost。首次预测请求的客户端预算为 3 秒并超时，原因未定位。修正轮询、对 localhost 禁用代理并延长预测请求预算后的完整场景通过。前两项属于验证器问题，首次预测超时仍未定位，现有证据不据此认定产品故障。
- 未发现需建立 Issue 的产品 bug 或需求。本次未覆盖在线 OpenAI、真实模型请求保存前中断、旅行/评测恢复、跨设备迁移及自然崩溃频率。

- 请求模型：`gpt-6-luna` / `high`；实际代理模型 ID：未知。
- 证据目录：`.strata/qa/round-003/recovery/`。
