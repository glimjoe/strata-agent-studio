# 第三轮体验记录：干净安装

结果：**PASS**（按指定基线完成主环境安装、Studio 首次启动和 local 研究；AgentScope、CAMEL 独立环境及相关扩展测试也通过）。本角色报告关联本轮总跟踪 [Issue #3](https://github.com/glimjoe/strata-agent-studio/issues/3)。没有发现有证据支持的新缺陷或需求候选，因此没有新建 Issue。

## 基线、模型请求与环境

- 角色：干净安装。
- 基线：`cb359947d1af950d006e018e54615a33b47f0f0a`；分支：`codex/pstack-round-003`。
- 请求模型：`gpt-6-luna` / `high`。当前工具没有返回服务端实际模型 ID，不能据此独立核实底层路由。
- 新源码副本：`/mnt/d/knowledgeBase/strada/.strata/qa/round-003/installation/source`。使用本地项目根目录执行 `git clone --no-hardlinks --no-checkout`，随后对冻结提交执行 detached checkout；未以远端 `main` 替代未推送基线。
- 主虚拟环境：`/tmp/strata-round003-install-20261128-1630`；没有复制或复用既有 `site-packages`。独立 CAMEL 环境：`/tmp/strata-round003-camel-20261128`。AgentScope 环境位于新源码副本的 `.strata-envs/agentscope`。
- 系统：WSL Ubuntu 24.04 LTS、Python 3.12.3、Git 2.43.0。这里复用了已有 WSL 操作系统，不代表在新建或全新安装的操作系统上验证。
- pip 缓存：默认目录 `/home/yangwei/.cache/pip`。安装日志显示 PyTorch wheel 和多个主依赖、独立框架依赖使用缓存；未复用任何已有虚拟环境。
- 安装网络使用 WSL 当前可用的 NAT 代理；对 PyTorch CPU wheel 索引的 HTTP 检查返回 200。未输出代理环境变量值。依赖安装联网；应用研究阶段没有调用在线模型、学术检索或实时资料。
- 未读取 `key.property` 或任何个人密钥。Studio 启动时显式设置空 `OPENAI_API_KEY`，并将 `--key-file` 指向本轮不存在的文件。

## 安装与独立框架

主环境按 [开发接手指南](../DEVELOPMENT.md) 的 WSL2 Ubuntu 24.04 / Python 3.12 快照路线执行：

```sh
python3 -m venv /tmp/strata-round003-install-20261128-1630
/tmp/strata-round003-install-20261128-1630/bin/python -m pip install \
  --disable-pip-version-check torch==2.15.0+cpu \
  --index-url https://download.pytorch.org/whl/cpu
PIP_CONSTRAINT=docs/environments/wsl2-ubuntu24.04-py312-studio.txt \
  /tmp/strata-round003-install-20261128-1630/bin/python -m pip install \
  --disable-pip-version-check -r requirements-studio.txt a2a-sdk==0.3.26
/tmp/strata-round003-install-20261128-1630/bin/python -m pip check
```

两次安装日志显示包安装成功；原长运行调用没有保留 shell 退出码。后续主环境 `pip check` 输出 `No broken requirements found.`。

AgentScope 通过项目安装器和对应 WSL 快照安装到 `.strata-envs/agentscope`，版本为 `1.0.10`：

```sh
PIP_CONSTRAINT=docs/environments/wsl2-ubuntu24.04-py312-agentscope.txt \
  /tmp/strata-round003-install-20261128-1630/bin/python scripts/framework_envs.py agentscope
```

安装主要写入 Windows 挂载目录，耗时约数分钟；完整 pip 日志保存在忽略证据目录。原安装调用在工具返回长运行会话时没有保留 shell 退出码；后续 SDK 版本、导入和 `pip check` 均已独立核实。CAMEL 为 `0.2.90`，MCP 为 `1.30.0`。

CAMEL 路径遇到一项安装器限制：把 `.strata-envs/camel` 预先设为指向 Linux `/tmp` 的符号链接后，Python 3.12 `venv.EnvBuilder` 因目标路径本身是符号链接而返回 `ValueError: Unable to create directory .../.strata-envs/camel`。这不是应用故障。随后在全新 `/tmp/strata-round003-camel-20261128` 创建虚拟环境，按 WSL CAMEL 快照和项目安装器中声明的 `camel-ai==0.2.90`、`mcp>=1.12,<2` 安装；安装成功后再将源码副本的 `.strata-envs/camel` 链接到该新环境。最终 AgentScope、CAMEL 和主环境各自的 `pip check` 均通过，两个 SDK 均可导入。通过 API overview 核对，菜单从安装前的 9 个模式增加到 10 个，包含 AgentScope 和 CAMEL。

## Studio 与 local 研究

在新源码副本根目录，以主虚拟环境启动 Studio，使用本轮新状态目录 `/mnt/d/knowledgeBase/strada/.strata/qa/round-003/installation/state`、`--repo` 指向源码副本、`--port 0`，并显式传入不存在的 key 文件路径。前台启动输出 `http://127.0.0.1:43511`。对该地址完成 HTTP readiness 请求并读取 `/studio/api/overview`，确认：

- `configured=false`；
- `head=cb359947d1af950d006e018e54615a33b47f0f0a`；
- 服务报告的模型和推理强度为 `gpt-6.1-terra` / `high`；
- 两种独立框架安装完成后，模式列表包含 10 项，包括 `agentscope`、`camel`。

随后向 `/integrations/research` 提交 `backend=local` 的问题“开发指南记录的 Python 基线是什么？”。研究 ID `4d626b1eb4234a30917df772fb8ed1fd` 返回 `completed`，结果含回答和 4 项引文，来源包括 `docs/DEVELOPMENT.md`、`docs/CONFIGURATION.md`、`docs/qa/round-002-handoff.md`、`docs/TESTING.md`。完整 HTTP 返回保存在忽略证据目录。

按 `/proc` 核对服务 PID `70755` 的 cwd、命令行、`--repo` 和 `--state` 都指向本轮目录后，通过启动会话的 Ctrl+C 停止；随后确认 PID 不存在，端口 `43511` 返回连接拒绝。日常 8765 服务和其他轮次服务没有被操作。

## 扩展路径验证

在新源码副本和新主虚拟环境运行 `python -m unittest discover -s tests -p test_research_extras.py -v`。7 项全部通过：AgentScope、AutoGen、CAMEL、GAIA 列表边界、GAIA local 评分、LangGraph、low-code local discovery。AgentScope 与 CAMEL 的用例实际以 `backend=local` 执行；本轮没有调用外部模型服务。测试退出码为 0。

## 问题、边界与证据

最初的后台启动包装尝试没有生成可用日志，HTTP readiness 在 90 秒后超时；没有找到与该次尝试对应的 Studio 进程，也没有触及日常服务。失败原因未完全定位。改用前台 WSL 会话后启动成功。另一次内联 shell 校验因变量被外层命令行提前展开而失败，之后改由证据目录中的 Bash 脚本执行，三套 `pip check` 和 SDK 导入均通过。这些是验证包装层问题，不是应用问题。

证据位于忽略目录 `.strata/qa/round-003/installation/`，包括安装日志、`overview.json`、`overview-after-frameworks.json`、`research.json`、测试日志和停止核对脚本。`setup.log` 是安装后的补充环境核对；其中 clone/checkout 命令是对当时实际命令的记录，不是首次克隆时同步生成的终端日志。CAMEL 的 `install-camel-symlink-attempt.log` 是在成功安装后、同一冻结代码上对符号链接路径限制的再次复现；原失败输出没有保存在该文件中。pip 日志保留了缓存命中记录。报告只描述本轮实测；未验证全新操作系统安装、在线模型权限、浏览器/Chrome 验收或全量测试套件。
