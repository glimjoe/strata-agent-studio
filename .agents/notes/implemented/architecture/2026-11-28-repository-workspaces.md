# Agent Note: 在仓库管理页切换独立任务空间

Status: implemented

## Problem

Studio 启动时绑定一个已有本地仓库，无法从页面连接 GitHub 或自建 GitLab、选择分支并拉取代码。任务、资料、记忆和训练权重共同绑定工作区，直接替换全局仓库变量会使请求和在途任务失去明确归属。[Issue #12](https://github.com/glimjoe/strata-agent-studio/issues/12)

## Decision

`Workspaces` 使用 `repositories.sqlite3` 管理仓库身份、连接和拉取状态，`Service` 绑定单仓库数据库与目录。同一仓库的分支共享任务、资料与记忆。HTTP 在入口解析 `/w/<id>`，切换通过整页导航进入工作区，无前缀始终指向启动仓库。新任务在绑定内保存仓库、分支和固定 SHA，旧记录的分支保持未知。启动仓库沿用原路径哈希状态目录。

托管仓库放在部署目录 `repos/<id>` 下。`objects.git` 保存完整历史与 `refs/strata/pins/<sha>`，`checkouts/<generation>` 是独立检出。校验提交、工作树归属与洁净状态后，一次目录事务发布分支、SHA 和代次。Git 读取视图从目录取得已发布 SHA。合成原地 checkout 中断实验得到旧 HEAD 与部分新文件并存，分代发布保留失败前的可用代码。

GitLab PAT 以 Fernet 密文保存，密钥位于服务账号代码和状态目录之外的受限用户数据目录。管理 API 只返回凭据是否已保存，研究任务和模型上下文不包含 PAT。受控 Git 进程通过 askpass 认证，保持 TLS 验证并禁用重定向。HTTP GitLab 需明确确认凭据明文传输。Git supervisor 持有仓库操作租约和独立限时，服务中断后仍会清理 Git 进程组。

## Related notes audit

检索 proposed、implemented、rejected 的仓库、工作区和隔离主题，未找到同题决定。[恢复尝试边界](../../implemented/feature/2026-11-28-visible-resume-attempts.md) 与本方案部分相关，继续保留原 ID、输入、固定提交与恢复事件，新增仓库归属。[最新检索响应](../../implemented/bug-fix/2026-11-28-latest-knowledge-search.md) 处理单页内查询顺序，仍适用。跨仓库采用显式 URL 与整页导航。

## Alternatives considered

- 所有任务与资料合并为一个 SQLite，便于全局查询与单库备份。它需要重写全部 SQL 的仓库约束、迁移旧工作区和调整 CLI 状态入口，当前没有跨仓库聚合需求，先复用现有边界。
- 直接 fetch 后在原工作树 checkout，目录结构更简单。受控中断证明文件可能部分更新而 HEAD 仍旧，选择分代工作树发布以保留失败前的可用代码。
- 使用系统凭据保险库，可复用操作系统保护。现有 WSL 未安装 keyring，前置依赖会阻断使用，选择成熟库加密与独立受限密钥文件，接受账号失陷仍可读取凭据的边界。
- 单页使用递增代号和 AbortController 丢弃旧响应，可免导航刷新。切仓不需要保留旧页面编辑状态，整页作用域导航更直接。

## Consequences

分库减少原状态迁移面，完整备份仍包含仓库目录、目录数据库和各工作区状态。旧 SHA 支持任务恢复与 CLI 复核，也持续占用对象存储。分代检出使用额外空间，清理保留仍在用、已修改或无法核验的工作树。密钥与业务备份分离，缺少密钥时需要重新录入 PAT。已发布代码和历史仍可读取。

## Verification

`test_repository_workspaces.py` 通过本地 Git smart HTTP 验证合成 PAT、工作树发布和失败保留、服务中断限时、旧会话 CLI 复核、任务固定 SHA、仓库间隔离及协议链接。`node tests/browser.mjs --repositories` 验证管理页和整页切换。正式内网 GitLab 的连通性及账号权限须在部署环境验证。
