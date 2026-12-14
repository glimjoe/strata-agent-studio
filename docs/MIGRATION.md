# 把工作区迁移到另一台电脑

只接手源码时，克隆仓库后按[开发指南](DEVELOPMENT.md)重新安装即可。希望接着旧任务继续时，按本页迁移个人状态。以下命令面向 macOS/Linux；在自己拥有的离线备份副本上执行。全程可以使用本地策略。

| 内容 | 位置 | 换机时的处理 |
| --- | --- | --- |
| 源码、测试、演示回放、文档 | Git 仓库 | 完整克隆，核对分支、提交和历史对象 |
| 真正的模型访问权 | `OPENAI_API_KEY` 或 `key.property` | 在新机通过自己的密码管理器重新配置，重启服务；公开仓库没有密钥 |
| 主环境、两个可选 SDK 环境 | `.venv/`、`.strata-envs/` | 在新机重建。解释器路径、平台和二进制 wheel 随机器变化 |
| 独立 Git CLI/演示历史 | 状态根目录的 `sessions.sqlite3`、`relay-cache/` | 整目录冷备份，保留合成仓库的隐藏 `.git`；换路径后更新 Git 调查映射 |
| Studio 研究、事件、输入资料、图、记忆、旧版演示数据 | 状态根下 `studio/<本地路径哈希或受管仓库ID>/sessions.sqlite3` | 同一数据库还保存 Studio 的 Git 原始调查。迁移后按旧 ID 打开并检查来源 |
| 训练权重、样本缓存 | 同一 Studio 目录的 `policies/*.pt`、`benchmarks/` | 随状态目录复制。训练报告在数据库，实际预测要读取配套的权重文件 |
| 仓库目录与已发布版本 | 状态根下 `repositories.sqlite3` 及可能的 WAL | 与各仓库数据库一起冷备份，保留仓库 ID 和发布记录 |
| 受管远程代码与 Git 历史 | 部署目录 `repos/<仓库ID>/` | 连同隐藏 Git 对象库、保活引用与工作树元数据保存，不能只复制可见代码文件 |
| 模型连接和勾选 | 状态根下 `repositories.sqlite3` 与凭据目录的 `model-provider.key` | 随状态库冷备份连接与目录，密钥按服务账号单独保存。缺少密钥时，在连接编辑页重新填写 API Key，获取模型并保存。 |
| GitLab PAT 的解密能力 | 服务账号数据目录中的 `repository-pat.key` | 密文在仓库目录库，密钥另行私下保管；不带密钥时在新机重新录入 PAT，不放进源码或公开业务备份 |

状态根目录默认为代码目录下的 `.strata`，启动时可用全局 `--state` 改写。启动本地仓库继续通过 Git 顶层绝对路径的 SHA-256 前 12 位选择子目录，受管仓库按稳定 ID 分区。同一本地仓库改名、更换用户名或挂载位置，仍会产生不同路径目录。旧 Git 引擎还把路径保存在 `runs.repo` 和 `runs.state` 的 `repo` 字段，后者用于恢复与重新读取 Git 对象。

仓库管理需要同时恢复目录库、各仓库任务库和部署目录的 `repos/`，单独恢复任务数据库不能补回 Git 对象。下面的异路径映射脚本面向原本地工作区；不要未经核对就用于受管裸对象库和 Git worktree 元数据。受管仓库优先按原路径冷恢复；改变部署位置时，还需核对绝对对象路径、工作树元数据与保存的调查路径，再验证旧 ID 和 SHA。配置与隔离边界见[仓库管理](REPOSITORIES.md)。

旅行规划和赛博小镇已停用。升级无需删表或清理数据。旧行程仍在工作区历史中，可查看结果与事件、导出已完成行程，无法新建或恢复。小镇状态和居民记忆随原数据库保留，当前版本不再初始化或提供交互入口。需要重现旧版行为时，在独立备份副本上使用旧版代码。静态回放仍包含成都行程。

## 旧电脑：制作可核对的备份

1. 在 Git 调查、研究台和训练面板各记下一项希望保留的任务 ID、状态和一个能核对的结果。记录正在使用的实际 `--repo` 与 `--state`。如果是研究外部仓库，下面的 `REPO` 指向**被调查的仓库**，`STATE` 仍指实际状态目录。
2. 让进行中的写入结束，或从界面取消并等到终态；用 Ctrl+C 关闭使用该目录的 Studio、CLI、独立 MCP 进程。冷备份时需保留 SQLite 数据库及可能存在的 WAL 文件。以下步骤不需要改动或删除原状态。
3. 先检查 `git status --short --branch`、`git branch -vv` 和 `git stash list`。尚未提交的文件单独私下交接，或保存为本地交接提交。需要的私有分支可随私下传输的 Git bundle 带走；已经写入公开仓库的提交可以直接克隆。

在旧机代码根目录执行；使用自定义参数时把前两行改为实际位置。

```sh
REPO=$(git rev-parse --show-toplevel)
STATE=$(cd .strata && pwd -P)
umask 077
TRANSFER=$(mktemp -d)
printf '%s\n' "$REPO" > "$TRANSFER/old-repo.txt"
printf '%s\n' "$STATE" > "$TRANSFER/old-state.txt"
git -C "$REPO" rev-parse HEAD > "$TRANSFER/old-head.txt"
git -C "$REPO" branch --show-current > "$TRANSFER/old-branch.txt"
tar -czf "$TRANSFER/state.tar.gz" -C "$STATE" .
(cd "$TRANSFER" && shasum -a 256 state.tar.gz > SHA256SUMS)
printf '将此目录通过私人渠道传到新机：%s\n' "$TRANSFER"
```

以上备份只含状态和定位信息。它可能包含原始提问、对话、记忆、导入的文档、调试轨迹和外部服务元数据，应通过个人加密存储或受控传输交接。API key 单独处理。使用 `sha256sum` 的 Linux 可将校验命令替换为 `sha256sum state.tar.gz > SHA256SUMS` 和 `sha256sum -c SHA256SUMS`。

需要保留尚未推送的 Git 历史时，可在旧机额外执行下面两条命令，然后传输整个目录。bundle 保存所列引用能到达的提交；只有 reflog 或悬空对象引用的调查起点，要先用一个本地分支固定对应 SHA，再生成 bundle。多个 stash 若都要保留，应逐项确认它们的提交可达。单独的非 Git 文件需要自行备份。

```sh
git -C "$REPO" bundle create "$TRANSFER/history.bundle" --all
(cd "$TRANSFER" && shasum -a 256 state.tar.gz history.bundle > SHA256SUMS)
```

## 新电脑：恢复到独立目录

先按[开发指南](DEVELOPMENT.md)克隆并安装环境。打开**新机器被调查仓库的根目录**。下文的 `TRANSFER` 改为实际收到的私人备份目录。若有 bundle，先运行 `git bundle verify "$TRANSFER/history.bundle"` 和 `git bundle list-heads "$TRANSFER/history.bundle"`；用 `git fetch "$TRANSFER/history.bundle" refs/heads/<旧分支>:refs/heads/<新的本地分支>` 取回需要的引用，再切换要继续开发的本地分支。尖括号中的文字替换为真实分支名。公开 main 可继续前进，旧任务仍需要其记录的原始提交对象。

以下命令使用新建的私有目录。之前在新机试启动产生的状态可以保留。只解包自行制作且已核对的归档。

```sh
TRANSFER=/path/to/received-backup
NEW_REPO=$(git rev-parse --show-toplevel)
(cd "$TRANSFER" && shasum -a 256 -c SHA256SUMS) &&
git -C "$NEW_REPO" cat-file -e "$(cat "$TRANSFER/old-head.txt")^{commit}"
```

两项都成功后再执行：

```sh
umask 077
restore_parent="${XDG_DATA_HOME:-$HOME/.local/share}/strata"
mkdir -p "$restore_parent"
RESTORED_STATE=$(mktemp -d "$restore_parent/restored.XXXXXXXX")
tar -xzf "$TRANSFER/state.tar.gz" -C "$RESTORED_STATE"
```

下面这段 Python 只处理解包后的副本。它先检查 SQLite 完整性、旧任务引用的 Git 起点以及新旧目录是否冲突，再更新两个路径字段并更名工作区。包括主仓库和合成演示仓库。若同一备份还包含其他被调查的仓库，先在 `pairs` 中补上它们的旧顶层绝对路径与新克隆位置，使各自的历史也能续跑。出现缺失对象时先取回对应提交，使用一份新的解包副本重新执行。

```sh
python3 - "$TRANSFER" "$RESTORED_STATE" "$NEW_REPO" <<'PY'
import hashlib, json, sqlite3, subprocess, sys
from pathlib import Path

transfer, restored, new_repo = map(Path, sys.argv[1:])
restored = restored.resolve()
old_repo = (transfer / "old-repo.txt").read_text().rstrip("\n")
old_state = (transfer / "old-state.txt").read_text().rstrip("\n")
pairs = [(old_repo, new_repo)]
if (restored / "relay-cache" / ".git").is_dir():
    pairs.append((str(Path(old_state) / "relay-cache"), restored / "relay-cache"))
# 有其他仓库时，在此添加 pairs.append(("/旧电脑/项目", Path("/新电脑/项目")))

def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

def slot(repo):
    return restored / "studio" / hashlib.sha256(repo.encode()).hexdigest()[:12]

paths = {old: git(new, "rev-parse", "--show-toplevel") for old, new in pairs}
if len(set(paths.values())) != len(paths):
    raise SystemExit("多个旧仓库映射到了同一个目录，请检查 pairs")
if any(not Path(new).is_absolute() for new in paths.values()):
    raise SystemExit("需要 Git 顶层绝对路径")
moves = [(slot(old), slot(new)) for old, new in paths.items()
         if old != new and slot(old).exists()]
if any(dst.exists() for _, dst in moves):
    raise SystemExit("目标工作区已存在，请从新的解包副本开始")
root_db = restored / "sessions.sqlite3"
dbs = [root_db] if root_db.is_file() else []
dbs.extend(sorted((restored / "studio").glob("*/sessions.sqlite3")))
if not dbs:
    raise SystemExit("找不到状态数据库，请检查 --state 和解包目录")

verified = set()
def check_commit(repo, sha):
    if (repo, sha) not in verified:
        git(repo, "cat-file", "-e", sha + "^{commit}")
        verified.add((repo, sha))

for file in dbs:
    with sqlite3.connect(file) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("完整性检查失败：" + str(file))
        for old, raw in db.execute("SELECT repo,state FROM runs"):
            if old not in paths:
                raise SystemExit("请在 pairs 中补充仓库：" + old)
            value = json.loads(raw)
            if value["repo"] != old:
                raise SystemExit("调查记录的路径字段不一致")
            check_commit(paths[old], value["head"])
        if file != root_db:
            owner = next((old for old in paths if slot(old) == file.parent), None)
            if owner is None:
                raise SystemExit("未知 Studio 子目录，请补充其仓库映射：" + file.parent.name)
            for (raw,) in db.execute("SELECT request FROM studio_runs"):
                check_commit(paths[owner], json.loads(raw)["head"])

for file in dbs:
    with sqlite3.connect(file) as db:
        for uid, old, raw in db.execute("SELECT id,repo,state FROM runs").fetchall():
            if old != paths[old]:
                value = json.loads(raw)
                value["repo"] = paths[old]
                db.execute("UPDATE runs SET repo=?,state=? WHERE id=?",
                           (paths[old], json.dumps(value), uid))
for before, after in moves:
    before.rename(after)
print("已核对数据库", len(dbs), "个，固定提交", len(verified), "个。")
print("恢复用 --state", restored)
PY
```

换机脚本保留原始事件、任务 ID、Git SHA 和结果。已导出的旧 Markdown 或用户在笔记里手写的本机路径会保留历史文字；从恢复后的 Git 调查界面重新导出，可得到新路径的复核命令。ANP 登记过的外部服务 URL 也应按新环境逐项复核。

## 新机验收与回退

从 **Studio 代码**根目录启动，并保持上面设置的变量。记下打印的服务地址。

```sh
.venv/bin/python strata.py --state "$RESTORED_STATE" studio --repo "$NEW_REPO" --port 0
```

| 在哪里检查 | 成功信号 |
| --- | --- |
| 研究台与 Git 调查台 | 旧任务 ID 可打开；事件、来源、原始提交与旧机一致。从已完成研究发起追问，生成新任务 |
| 知识、记忆与工作流 | 搜索一段旧资料，读到之前保存的记忆和图 |
| 训练与评测 | 打开一份旧训练，使用“加载检查点预测”得到两步动作和注意力数值 |
| 独立 Git CLI | 从另一个终端执行 `.venv/bin/python strata.py --state "$RESTORED_STATE" resume <旧CLI任务ID>`，再执行同一前缀的 `verify <旧CLI任务ID>`，应有观察记录且 `mismatches` 为空。新终端先重新设置实际路径变量 |
| Studio 内的原始 Git 引文 | 点击报告中的 Git 调查链接。通过 CLI 复核这类 ID 时，将 `--state` 指向 **Studio 的十二位子目录**，其中包含该 ID 的 `runs` 表 |
| 在线能力 | 配好自己的密钥后另外运行一次 Terra ReAct。离线数据恢复成功与新账户授权是两项独立验收 |

重启会把仍然标为排队、运行中或取消中的任务标为 `interrupted`。研究任务恢复时尝试复用已落盘步骤；训练中途恢复会重新执行训练，仅完成的权重支持加载预测。远程请求在本地保存结果前已经成功时，恢复可能再次请求并计费。

同一状态目录同时交给一个 Studio 进程。验证失败时停止副本上的进程，继续使用旧机原状态；修复映射后从保留的原归档解包到**另一个空目录**重试。已经在新机产生的新任务使用该次启动的 `--state`，后续启动记得沿用。

## 已复演的交接场景

2026-11-27 在同一台 Apple Silicon Mac 上，用从公开远端克隆的代码建立新环境和两套独立 SDK。旧仓库与新仓库位于不同绝对路径，备份后移走了旧目录。按本页步骤恢复的隔离样本通过了以下检查：

- 独立 CLI 的两个未完成调查（项目本身、合成演示仓库）均按原 ID 续跑完成，重新读取 Git 对象时都有观察记录，差异数为零。
- Studio 内读到了原始 Git 调查、已完成研究和事件，并以旧研究为父任务完成了一次新研究。
- 一段导入资料可检索，已写入的语义记忆、自定义工作流和小镇时钟均保留。
- 从原训练 ID 加载了迁移后的权重，取得两步预测和注意力矩阵。独立 A2A SDK 能在恢复后的服务上发现、提交并读取任务。

本次迁移样本使用本地策略和隔离数据。跨物理设备、不同操作系统、真实用户工作区与新机 OpenAI 权限需在实际目标机分别验收。
