# 仓库管理与任务空间交付记录

日期：2026-11-28（Asia/Shanghai）。基线为 `25a2a7ec47d843d015cf6a1726faed8db5966852`，功能分支为 `codex/repository-workspaces`，关联 [Issue #12](https://github.com/glimjoe/strata-agent-studio/issues/12)。Chrome 启动排查保留在独立分支，本轮从已合并基线开始。

## 范围

增加仓库管理页：公共 GitHub 匿名读取，内网/自建 GitLab PAT 读取；配置后获取分支，选择分支拉取完整历史及代码到部署目录 `repos/`。多个仓库以单选框切换任务空间。按仓库隔离任务、资料、记忆及产物，同仓库分支共享历史；新任务固定仓库、分支和提交。

补充连接失败反馈、PAT 替换、异步操作状态与 SHA 显示、更新失败保留上次可用版本。范围包括 Studio、Git 调查、SSE、导出和协议入口的作用域；保留无作用域入口与既有本地工作区。没有新增定时同步、删除仓库、推送/PR/合并或公网多用户认证。

## 取舍与准备证据

先分别核对后端持久化、前端/HTTP 与历史约束，再比较两个结构不同的方案：保留每仓库数据库，或把所有执行数据迁入共享 SQLite。独立设计评审推荐前者；共享目录表仍负责统一管理，既有数据库、工作区租约和 CLI 入口继续适用。切仓使用显式 URL 与整页导航，不维护可变的全局活动仓库。

原地更新的合成中断实验使用 64 个文件，在 Git checkout 写入第一个新文件后受控 SIGKILL。结果为 HEAD 仍指旧提交、1 个文件已有新内容，证据保存在 `checkout-interrupt-proof.json`。因此远程更新采用独立工作树验证后发布目录记录，保留旧 active。该实验不是生产故障，也不用于报告性能。探针初稿曾遇到文件删除/重建竞态，修正探针并清理其临时目录后，才取得上述有效收据。

现有 WSL 主环境含 cryptography `50.0.2`，未安装 keyring。PAT 用成熟 Fernet 库加密，密钥位于独立受限的服务账号目录，不依赖新增系统密钥服务。GitLab 的 Git 读取只需 `read_repository`；HTTP PAT 需明确确认明文传输，HTTPS 保持证书验证。[GitLab 说明](https://docs.gitlab.com/user/profile/personal_access_tokens/) · [Fernet 说明](https://cryptography.io/en/latest/fernet/)

新决策见[仓库任务空间笔记](../../.agents/notes/implemented/architecture/2026-11-28-repository-workspaces.md)。操作方法见[仓库管理手册](../REPOSITORIES.md)，接口与部署条件分别见[接口手册](../INTERFACES.md)和[配置参考](../CONFIGURATION.md)。

## 验证范围

实现者在 WSL Ubuntu 24.04、Python 3.12.3、Node.js 24.19.0 和 Linux Chrome 158 中完成以下检查，退出码均为 0。测试使用临时状态、合成资料和本地策略，不读取真实密钥或日常数据，也不调用在线模型。

| 检查 | 实际结果 |
| --- | --- |
| `.venv/bin/python -m unittest discover -s tests -v` | 39 项通过，无跳过，包含已安装的真实研究 SDK 本地路径 |
| 仓库专项 `test_repository_workspaces.py` | 最终源码复验 4 项通过；含旧 SHA 评测、PAT 密钥丢失后重录和服务硬中断 |
| `node tests/browser.mjs --repositories` | 双仓库认证、分支、在途 SSE 整页切换、历史、导出、Git 链接及移动宽度通过 |
| `node tests/browser.mjs --studio` 与无参数 Git 浏览器 | 原有工作台和 Git 调查交互通过 |
| `.venv/bin/python strata.py eval` | 四个 Git 评测通过 |
| `npm run verify-notes`、`git diff --check` | 15 篇笔记通过、无空白错误 |

公共 GitHub 另外通过产品 Git supervisor 实际匿名查询分支并完整拉取本项目 main：读到两个分支、main 26 个提交，非浅克隆。此结果只验证公开仓库读取。认证行为由合成 Git smart HTTP 服务验证；它不替代真实 GitLab 的部署验证。仓库管理浏览器入口已加入 CI，本轮尚未发布分支，未声称远端 CI 已执行。

## 独立验收与页面实操

独立验收固定提交 `e8f90c31e2751d3f96797c28f08d5649af73c24e`，开始和结束时源码均干净。验收代理按项目配置请求 `gpt-6.1-terra` / `high`，当前工具不能独立自证实际模型身份。验收者亲自复跑全量 unittest（39 项通过，无跳过）、仓库管理 Chrome、隔离状态 Git eval（4/4）、15 篇笔记及空白检查，均通过。随后主代理只补充验证记录和接口说明，未再改产品源码、测试或 CI。

补充 TLS 探针在临时目录生成自签名证书并启动本地 HTTPS 服务。即使进程环境设置 `GIT_SSL_NO_VERIFY=true`，产品 `GitOperation` 仍拒绝证书并返回固定 TLS 错误。结合源码及真实 Git HTTP 用例，核对 PAT 通过 supervisor 的标准输入和 askpass 传递、密文落盘、HTTP 明确确认、重定向禁止及限时租约。没有发现阻断交付的问题。

主代理另外在隔离预览服务通过页面完成公共 GitHub 配置：读取两个分支，选择 main 并拉取，核对已发布 SHA 为 `25a2a7ec47d843d015cf6a1726faed8db5966852`、代码路径在部署目录 `repos/` 下；单选切换后地址保留仓库 ID。使用未配置模型的本地策略提交文档研究，任务完成且显示 main、同一固定 SHA、文档来源与带仓库前缀的导出链接。桌面页面实看仓库列表和单选状态；390px 场景由独立 Chrome 验证。

本机预览启动器最初只等 10 秒，未等到依赖加载完成便终止自己的子进程；延长预览启动等待后服务正常启动。这是验收启动器的等待设置，不作为产品中断失败或性能结论。浏览器等待“拉取完成”的一次短等待也先超时，后续页面明确显示拉取完成，再进行空间切换与任务验证。

独立原始日志为 `terra/unittest.log`、`terra/browser.log`、`terra/eval.log`、`terra/notes.log`、`terra/tls.log`，TLS 探针为 `terra/tls_probe.py`，均位于本轮忽略材料目录。预览的临时状态与进程清单另放在 `preview/`，不作为部署配置提交。

没有提供真实内网 GitLab 的地址与 PAT，本轮不能据此声称该实例可达或真实权限已通过。原始设计、探针和后续验证材料保留在忽略目录 `.strata/qa/repository-workspaces/`，不把本机路径作为公开证据链接。
