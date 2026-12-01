# 配置与运行边界

本页按 [CLI](../strata/cli.py)、[模型适配器](../strata/studio/model.py)、[任务协调器](../strata/studio/service.py) 和 [索引器](../strata/studio/knowledge.py) 的当前实现说明配置。安装步骤见 [开发接手指南](DEVELOPMENT.md)，页面操作见 [使用手册](USER_GUIDE.md)。

## 平台与解释器

应用面向 macOS、Linux，Windows 使用 WSL2。原生 Windows 的 Git 对象读取会因 selector 不能监听子进程管道而报 `WinError 10038`，完整 Studio 还依赖 `fcntl`。WSL2 中需使用 Linux 的 Python、Git、环境目录与 Chrome 测试程序。

Python 支持范围见主依赖和开发指南，现有 CI 使用 3.13。主环境安装 NumPy、PyTorch、MCP、LangGraph、AutoGen；AgentScope 与 CAMEL 位于 `.strata-envs/<框架>/bin/python`。框架菜单只检查隔离解释器是否存在，包损坏仍会在运行时失败。

## Studio 启动参数

全局 `--state` 写在子命令前。以下示例在代码根目录执行，路径按本机实际位置替换：

```sh
.venv/bin/python strata.py --state /path/to/private-state studio \
  --repo /path/to/research-repo --key-file /path/to/key.property --port 0
```

| 参数 | 默认值与含义 |
| --- | --- |
| `--state` | **代码根目录**下的 `.strata`；控制持久状态根目录 |
| `studio --repo` | 代码根目录；指定启动时的本地 Git 仓库，需有可读取的 HEAD；无仓库前缀的旧入口始终使用该仓库 |
| `studio --key-file` | 代码根目录的 `key.property`；密钥文件位置 |
| `studio --port` | `8765`；`0` 由操作系统分配端口，以终端输出为准 |
| `studio --open` | 默认关闭；启动后打开默认浏览器 |

显式传入的相对路径相对于启动进程的工作目录；默认路径由代码文件位置计算。启动本地仓库保留按顶层绝对路径哈希选择的工作区，页面添加的受管仓库使用稳定 ID 对应的工作区。同一状态目录由一个 Studio 宿主管理，各仓库继续持有工作区租约。路径布局、备份和换机见 [迁移与恢复](MIGRATION.md)。

服务固定绑定 `127.0.0.1`，Host 需与实际端口对应的 `127.0.0.1` 或 `localhost` 一致，存在 Origin 时必须同源。当前没有公网监听参数或用户登录功能。反向代理、容器与外部平台接入需先核对这些访问条件，接口示例见 [本机接口](INTERFACES.md)。

## 仓库管理与凭据

通过“更多工具”中的“仓库管理”填写远程克隆地址，获取分支并选择要拉取的代码。GitHub 支持公开 HTTPS 仓库匿名读取；GitLab 支持自建/内网 HTTP(S) 地址和 PAT，包含嵌套命名空间与自定义端口。SSH 和 GitHub 私有仓库认证不属于此入口。

新代码位于服务部署目录 `repos/<仓库ID>/`，而不是 `--repo` 指定目录的子目录。`--state` 管理目录元数据、任务与产物，不改变代码副本的部署位置。每个仓库独立保存执行数据，同一仓库的各分支共享历史与资料；切换后的页面使用 `/w/<仓库ID>/…` 地址。操作步骤见[仓库管理](REPOSITORIES.md)。

PAT 用于 GitLab Git 连接，与下面的 OpenAI API key 分开。PAT 保存后不回显，不写入 Git 远程 URL、仓库配置或研究任务。服务使用 Fernet 保存密文，独立密钥默认位于 `$XDG_DATA_HOME/strata/credentials/repository-pat.key`，未设置 XDG 时使用 `~/.local/share/strata/credentials/repository-pat.key`。凭据目录权限为 `0700`、密钥为 `0600`，且属于服务账号；不符合时明确拒绝使用。缺少密钥时需要重新填写 PAT 才能继续网络读取，已保存代码与业务数据不因此删除。保持服务账号对状态、代码和密钥目录的访问权限，按[迁移指南](MIGRATION.md)备份。

HTTPS 必须通过证书验证，自建实例的企业 CA 由部署环境提供。HTTP GitLab 需要明确确认 PAT 明文传输，不自动从 HTTPS 降级。请填写不含用户名、密码、查询参数或片段的克隆地址，PAT 在单独字段输入。GitLab 读取分支和代码只需 `read_repository` 权限。[GitLab 官方说明](https://docs.gitlab.com/user/profile/personal_access_tokens/)

## OpenAI 凭据与模型

工作台右下角「模型 → 管理模型服务」可配置多个 DeepSeek、ChatGPT 与自定义连接。每条连接有独立 Key，并与同一状态目录的仓库共用。账号目录、勾选与 Key 密文保存在状态根的 `repositories.sqlite3`，解密密钥为凭据目录中的 `model-provider.key`，沿用目录 `0700` 和文件 `0600` 的权限要求。换域需重新填写该地址的 Key。设置即刻生效，操作和默认地址见[工作台模型服务](MODEL_PROVIDERS.md)。

启动配置的 OpenAI 连接按以下顺序读取凭据。非空 `OPENAI_API_KEY` 环境变量 → `--key-file` 指向的文件。文件可以是一行原始密钥，也支持 `OPENAI_API_KEY=…`、`openai.api_key=…`、`api_key=…` 或 `key=…`。`.env` 不会被应用自动加载。

密钥在服务初始化时读取；修改后重启服务。`overview.configured` 只表示读到了非空密钥，实际账户权限与请求结果需要另外验证。未配置时可在界面选择本地策略，首次使用步骤见 [使用手册](USER_GUIDE.md)。

启动配置固定请求 `https://api.openai.com/v1/responses`，模型与推理强度分别是源码常量 `MODEL="gpt-6.1-terra"`、`EFFORT="high"`。没有 Studio 的 `--model` 参数，也没有读取 `OPENAI_MODEL` 或 `OPENAI_BASE_URL` 的配置逻辑。Git 调查命令中的 `--model` 指本机 Ollama，属于独立路径。

传输优先使用 PATH 中的 curl，没有 curl 时使用 urllib。curl 的连接超时为 12 秒、请求上限为 120 秒；失败不会自动切换为本地任务。研究可按原 ID 恢复，执行语义见 [使用手册](USER_GUIDE.md)。

## 后端与网络开关

| 场景 | 何时联网／传递什么 |
| --- | --- |
| 本地研究、检索、工作流、小镇、训练、常规本地评测 | 运行阶段使用本机代码、Git 与 SQLite；依赖安装另需下载包 |
| 在线研究或 OpenAI 对话 | 发送问题、所选证据／记忆及相应角色输入；具体内容可在轨迹与上下文事件中核对 |
| 学术检索 `web:true` | 可请求 Crossref，发送检索词；本地策略也会使用此开关 |
| 旅行 `live_data:true` | 请求 Open-Meteo 地理编码及天气、Wikipedia 地点和 OpenStreetMap Nominatim 住宿候选；不提供实时房价 |
| BFCL | 首次通过 curl 从 GitHub 下载固定版本样本并缓存，再调用 OpenAI；普通本地评测不下载该题库 |
| 双向盲评 | 把两份报告正文及部分来源片段发送到模型，交换顺序评审两次 |
| GAIA 格式评分 | 使用本地提供的两段 JSONL 文本完成评分 |

`backend:"local"` 只控制执行后端；学术检索和实时旅行各有独立开关。HTTP `/studio/api/runs` 同时省略 backend 和 connection_id 时默认 OpenAI，低代码 `/integrations/research` 和内置 A2A 适配器默认使用 local。训练按钮显式使用 local。各入口默认值不要互相套用。

## 输入与索引限制

| 输入 | 当前限制 |
| --- | --- |
| Studio POST | JSON 对象，请求体 1–65536 字节；即使无参数也发送 `{}` |
| 研究问题 | 去空白后非空，原始长度最多 1200 字符 |
| 研究上下文 budget | 整数 600–18000，默认 8500；打包器预算统计证据与记忆的序列化字符数 |
| 导入资料 | 标题非空、最多 160 字符；正文非空、最多 12000 字符 |
| 手工记忆／小镇消息 | 分别最多 3000／800 字符，且不能为空 |
| Git 索引 | 最多 100 个受支持的常规文本文件，单文件最多 96000 字节；候选路径读取本身也有上限 |

索引支持 `.py`、`.md`、`.js`、`.mjs`、`.html`、`.css`、`.toml`、`.json`、`.yml`、`.yaml`。隐藏路径、路径中匹配 secret／credential／password／key.property 的文件，以及正文命中部分密钥格式的文件会被跳过。过滤不是完整的内容分级；是否导入或让模型使用某份资料由使用者判断。

缺少 NumPy 时检索器回退为 BM25；主依赖齐备时使用 BM25 + 语料 SVD/LSA + 倒数排名融合。超长单行的已知切片缺陷与临时处理办法见 [issue #1](https://github.com/glimjoe/strata-agent-studio/issues/1)。

## 独立 Git CLI

```sh
python3 strata.py --help
python3 strata.py ask --help
python3 strata.py resume --help
```

| 命令 | 用途与主要参数 |
| --- | --- |
| `demo` / `serve --repo PATH` | 启动合成演示／自己的仓库调查台；支持 `--port`、`--open`、可选 Ollama `--model` |
| `ask QUESTION --repo PATH` / `ask QUESTION --demo` | 新建调查；可显式 `--target`，历史 `--window` 默认 64、范围 1–128 |
| `resume ID` | 继续调查；待确认时可加 `--target` |
| `ask` / `resume` 的 `--budget` | 本次推进步数，默认 132、范围 0–132；`--json` 返回结构化结果 |
| `report ID --format md\|json` | 读取既有调查；默认 Markdown |
| `verify ID` | 根据记录的 Git 对象重读证据；不匹配或没有观察时退出码为 1 |
| `eval` | 在临时合成仓库上核对四个有真值的历史案例 |

Git 调查的 budget 是**步数**，Studio 的 budget 是**上下文字符数**；Git 完成状态为 `complete`，Studio 为 `completed`。面向另一台电脑交接时保留它们各自的 ID、固定提交及状态目录。目标语法与完整示例见 [Git 调查指南](GIT_AGENT.md)。
