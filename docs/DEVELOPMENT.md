# 在新电脑继续开发

读完本页应能在一台空机器上克隆代码、启动完整工作台、提交一项本地研究，并找到下一次修改的入口。已有任务、记忆或模型权重需要另外迁移。接手顺序如下。

| 要做的事 | 入口 |
| --- | --- |
| 安装、首次验收、日常迭代、发布 | 本页 |
| 配置 GitHub/GitLab、拉取分支、切换仓库任务空间 | [仓库管理](REPOSITORIES.md) |
| 操作工作台、选择策略、恢复任务与追问 | [工作室使用手册](USER_GUIDE.md) |
| 查启动参数、密钥优先级、联网条件和平台限制 | [配置参考](CONFIGURATION.md) |
| 选择测试入口、判断跳过用例与 CI 覆盖 | [测试指南](TESTING.md) |
| 找到模块、状态机、数据表和改动影响 | [开发架构](ARCHITECTURE.md) |
| 记录工程取舍、查阅旧决定和校验笔记 | [决策笔记约定](../.agents/notes/AGENTS.md) |
| 复核工作台五项改进与验收场景 | [项目调查工作台改进方案](WORKBENCH_ROADMAP.md) |
| 调用工作台 HTTP、MCP、A2A，定位协议问题 | [本机接口手册](INTERFACES.md) |
| 带走进行中的调查、历史、资料、训练权重 | [工作区迁移与恢复](MIGRATION.md) |
| 对照已有业务结果、查看演示与已知边界 | [验收记录](ACCEPTANCE.md)、[课程对照](CURRICULUM.md)、[Git 调查指南](GIT_AGENT.md)、[面试演示稿](../INTERVIEW.md) |

## 1. 取得代码和工具

在 macOS 或 Linux 终端执行下面的命令。Windows 使用 WSL2 的 Linux 终端及 Linux Python。项目位于 Windows 挂载目录时，可把虚拟环境放在 WSL 的 Linux 文件系统，并在项目中用 `.venv`、`.strata-envs` 链接保留既有入口。Git 对象读取用 selector 监听子进程管道，原生 Windows 会报 `WinError 10038`；Studio 工作区租约使用 Unix 的 `fcntl`，启动脚本和独立框架也使用 POSIX 路径。WSL2 的 Chrome 验收需要可由 Linux 直接运行的 Chrome。

```sh
git clone https://github.com/glimjoe/strata-agent-studio.git
cd strata-agent-studio
git status --short --branch
git rev-parse HEAD
git rev-parse --is-shallow-repository
python3 --version
git --version
curl --version
```

默认分支为 `main`，完整克隆的最后一项 Git 检查应输出 `false`。历史调查需要旧提交对象。先前用浅克隆下载时，可在有网络时执行 `git fetch --unshallow`。此前有尚未推送的分支、修改或旧机器的运行记录时，先看迁移页的旧机步骤。

开发基线是 CPython 3.13；原 Mac 使用 3.13.18 / arm64，GitHub 自动验收使用 Ubuntu / Python 3.13。使用 Python 3.11 或 3.12 时按主依赖范围安装，并在本机运行下面的验收。前端文件由 Python 直接提供，启动没有 npm 构建步骤。跑浏览器测试需要 Node.js 22+ 和 Chrome。Linux 可能需要由系统安装与 Python 对应的 `venv` 组件。

## 2. 创建主环境

```sh
python3 -m venv .venv
```

在 **Apple Silicon + Python 3.13** 上，可按交付时的包版本重建。下列命令也安装独立 A2A 验收客户端。

```sh
.venv/bin/python -m pip install -c docs/environments/macos-arm64-py313-studio.txt \
  -r requirements-studio.txt 'a2a-sdk==0.3.26'
.venv/bin/python -m pip check
```

在 **Linux CPU** 上可沿用仓库 CI 的安装顺序。

```sh
.venv/bin/python -m pip install 'torch>=2.7,<3' --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install -r requirements-studio.txt
.venv/bin/python -m pip check
```

其他受支持的 macOS/Python 组合直接执行第二条安装主依赖的命令。需要运行独立 A2A 客户端时，额外执行 `.venv/bin/python -m pip install 'a2a-sdk==0.3.26'`。安装成功后，`pip check` 应报告依赖一致。版本快照是 pip constraints，记录环境中已经解析的包版本；它不安装额外工具，也不固定跨平台二进制文件。

### 启用四个研究框架

LangGraph 与 AutoGen 已在主环境。AgentScope 与 CAMEL 需要两个独立解释器。Mac 基线的完整安装命令如下，从仓库根目录运行。

```sh
PIP_CONSTRAINT="$PWD/docs/environments/macos-arm64-py313-agentscope.txt" \
  .venv/bin/python scripts/framework_envs.py agentscope
PIP_CONSTRAINT="$PWD/docs/environments/macos-arm64-py313-camel.txt" \
  .venv/bin/python scripts/framework_envs.py camel
.strata-envs/agentscope/bin/python -m pip check
.strata-envs/camel/bin/python -m pip check
```

其他平台运行 `.venv/bin/python scripts/framework_envs.py all`，让 pip 选择对应发行包。打开已有工作台时刷新页面，确认研究策略菜单包含这两项。主环境记录为 NumPy 2.5.5、PyTorch 2.15.0、MCP 1.30.0、LangGraph 1.2.24 和 AutoGen AgentChat 0.7.4。独立 SDK 分别为 AgentScope 1.0.10 与 CAMEL 0.2.90。依赖声明与快照可直接对照。[主依赖](../requirements-studio.txt) · [Mac 环境快照](environments/) · [独立环境安装器](../scripts/framework_envs.py)

WSL2／Ubuntu 24.04、Python 3.12.3 的已验收版本另见 [主环境快照](environments/wsl2-ubuntu24.04-py312-studio.txt)、[AgentScope 快照](environments/wsl2-ubuntu24.04-py312-agentscope.txt) 和 [CAMEL 快照](environments/wsl2-ubuntu24.04-py312-camel.txt)。重建这一版本时，先从 Linux CPU 索引安装 `torch==2.15.0+cpu`，再将对应快照作为 pip constraints 安装主依赖和独立 A2A 客户端；隔离环境的用法与上面的 Mac 示例一致，替换快照路径即可。本机目录、启动方式和验收结果见 [WSL2 运行记录](ACCEPTANCE.md#2026-11-28-wsl2-运行与完整本地验收)。

## 3. 启动并验证一项研究

从仓库根目录启动，全局参数 `--state` 放在子命令前。完整工作室默认研究自身，可通过 `studio --repo /path/to/project` 研究另一个已有提交的 Git 仓库。

```sh
.venv/bin/python strata.py --state .strata studio --repo . --port 8765
```

保留这个终端，在浏览器打开它打印的地址。端口已被占用时传 `--port 0` 获得空闲端口。在另一终端从同一仓库根目录执行下面的验收，按实际地址设置 `BASE`。

```sh
export BASE=http://127.0.0.1:8765
curl -fsS "$BASE/studio/api/overview" | .venv/bin/python -c \
  'import json,sys; v=json.load(sys.stdin); print(v["repo"], v["head"], v["model"], v["effort"], v["modes"])'
curl -fsS -H 'Content-Type: application/json' \
  -d '{"question":"查找本仓库的 Git 提交证据","backend":"local"}' \
  "$BASE/integrations/research" | .venv/bin/python -c \
  'import json,sys; r=json.load(sys.stdin); print(r["id"],r["status"],r["citations"]); assert r["status"]=="completed" and r["answer"] and r["citations"]'
```

核对返回的 HEAD 与 `git rev-parse HEAD`。第二条命令会在当前状态目录保存一份离线研究报告，可在研究台最近任务中按 ID 打开。完整安装时策略菜单有 10 项。

### 启用真实 OpenAI 模型

优先使用新机密码管理器向进程提供 `OPENAI_API_KEY`；也可用编辑器在仓库根目录写入 `key.property`，一行原始 key。使用后一种方式时执行 `chmod 600 key.property` 和 `git check-ignore key.property`。环境变量优先，指定其他位置使用 `studio --key-file /绝对路径/key.property`。模型配置在启动时读取，变更后重启自己的服务。

`overview.configured=true` 表示服务读到了密钥。要验证新机账户权限，在研究台选择 ReAct 与 OpenAI，让它“调用 commit_history，指出最近的一次提交”，在轨迹核对模型名 `gpt-6.1-terra`、推理强度 `high`、工具结果、token 用量和引文。此操作会向 OpenAI 发送选入上下文的资料，按自己的账户计费。公开演示与本地策略可独立运行。

## 4. 开始修改与回归

协作人数与检查范围按[任务流程](AGENT_WORKFLOW.md)选择。简单文档直接完成，纯验证没有候选就结束；不要为固定角色链额外创建实现交接或重复报告。

非平凡改动前先按 [项目协作规则](../AGENTS.md) 检索并写或更新决策笔记。方案落地时，笔记与代码同批转为已实现；机械性小改不立笔记。修改笔记后从项目根目录运行：

```sh
npm run verify-notes
```

笔记工具需要 Node.js 22.6+，使用内置类型擦除，无需 `npm install`。CI 独立运行同一校验入口；应用启动与 Python 依赖安装方式保持原有流程。

```sh
git switch -c feature/my-change
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python strata.py eval
node tests/browser.mjs --studio
node tests/browser.mjs --providers
node tests/browser.mjs
node tests/browser.mjs --replay
```

工作台和浏览器验收各自使用临时状态目录，可与开发服务并行。前端改动保存后刷新页面；Python 模块改动后结束自己启动的进程并重启。需要看到未发布源码的实际页面时访问本机工作室。检索仓库走 Git 提交对象，只有已提交文件才会参与仓库索引；另可从「知识与记忆」导入文本。

| 改动 | 最小复验与成功信号 |
| --- | --- |
| Git 解析、查证、并发 | `.venv/bin/python -m unittest discover -s tests -p 'test_agent.py' -v`；再运行 CLI 的 `eval`，四个已知历史案例通过 |
| 研究循环、存储或工作流 | 运行 `test_studio.py` 和 `test_research_extras.py`（同上替换文件名）；从浏览器提交任务，打开事件和原始引文 |
| 框架或模型 | 查看 unittest 的 `skipped` 数。两个隔离环境和主依赖齐备时，四个真实 SDK 的用例都应显示 `ok`；在线模型另做一次显式验收 |
| 模型服务与工作台选模 | 运行 `test_model_providers.py` 和 `node tests/browser.mjs --providers`，从模型目录、工具回传到手机追问和报告导出，使用临时状态和本机模拟服务 |
| 页面、图编辑器、训练面板 | `node tests/browser.mjs --studio`，覆盖工作台主要页面、训练检查点预测、注意力数值与手机宽度 |
| 协议、公开回放 | 运行[接口手册](INTERFACES.md)中的 MCP/A2A 验收；`node tests/browser.mjs --replay` 验证三份静态样例 |
| 研究新能力 | 为输入、可观察输出和失败路径补一项针对性测试。Git 分支提交后再用本仓库的 HEAD 查证效果 |

## 5. 提交、发布与接班

提交前执行 `git diff --check`、`git status --short --branch`；按文件添加改动后用 `git diff --cached --stat` 和 `git diff --cached` 核对公开内容。可以把功能分支推到有写权限的远端并开 PR。公共仓库可匿名克隆，写入时使用新机上的 GitHub 登录。合并到 `main` 后查看 [Verify Studio](https://github.com/glimjoe/strata-agent-studio/actions/workflows/verify.yml)。CI 安装主环境，运行 Python、CLI、Studio 与独立 Git 浏览器验收。两个隔离 SDK、独立 A2A 客户端、真实模型及静态回放另有上面的本地验收。

GitHub Pages 读取 `main` 的 `/docs`。更换样例时，先用下面的命令查看导出器参数；选择已经完成且适合公开的自仓库调查与训练任务。导出器从现有 `docs/replays.json` 原样沿用成都回放，无需旧版 `--travel` 参数。在临时文件检查问题、参数、回答、链接和地名，再替换 `docs/replays.json`。公开页面没有模型服务。构建结束后可从公开地址复跑浏览器验收。

```sh
.venv/bin/python scripts/export_replays.py --help
node tests/browser.mjs --replay https://glimjoe.github.io/strata-agent-studio/
```

下一位接手者需要四项信息：交付分支及提交、实际跑过的命令与结果、仍在处理的问题、是否另有私下传递的工作区备份。评测数字和平台边界更新到[验收记录](ACCEPTANCE.md)；已确认的架构和接口变化更新对应手册。

## 排错速查

| 现象 | 定位方法 |
| --- | --- |
| 端口可访问但历史为空 | 比较 `overview.head`、启动命令的 `--repo` 和 `--state`；路径变化按迁移手册对照目录哈希 |
| “同一工作区已有 Studio 运行” | 使用已打印的服务地址，或换一个独立 `--state`。换端口仍指向同一状态库时，独占租约仍生效 |
| 外部框架缺失，或点开后提示导入失败 | 检查对应的 `.strata-envs/<name>/bin/python`，用该解释器运行 `-m pip check`，再运行对应 SDK 测试。菜单只检测解释器存在 |
| 浏览器测试找不到 Chrome | 确认 `node --version`，用 `CHROME_BIN` 指定真实 Chrome 可执行文件；Linux CI 使用 `/usr/bin/google-chrome` |
| OpenAI 401/403、模型不可用或 TLS 中断 | 核对环境变量优先级、API 账户权限和到官方服务的网络。修复后在原研究记录点恢复，查看 `checkpoint.replay` 和新事件 |
| 训练权重找不到 | 确认训练任务已完成，并核对所选工作区下的 `policies/<任务ID>.pt`。数据迁移须同时携带数据库和此文件 |
| 远端平台访问本机接口失败 | 服务绑定回环地址且校验 Host/Origin。在本机测试工具定义；远端平台部署需要另行设计可达地址与访问控制 |
