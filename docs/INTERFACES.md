# 本机工作室接口

先按[开发指南](DEVELOPMENT.md)启动 Studio。以下路径均相对于终端打印的地址，示例请求显式选择本地策略。服务绑定 `127.0.0.1`，接受实际端口对应的 `localhost` 或 `127.0.0.1` Host；浏览器写请求需同源。POST 请求体为 JSON 对象，Studio 模式上限 65,536 字节。无参数 POST 也传 `{}`。[HTTP 边界](../strata/server.py) · [Studio 路由](../strata/studio/http.py)

## 仓库目录与请求作用域

目录管理使用全局 `/studio/api/repositories`。已拉取成功的仓库在自己的 `/w/<仓库ID>/…` 路径下提供 Studio、Git 调查、SSE、下载与协议入口。下面的研究示例默认作用于启动仓库；访问其他仓库时，将 `BASE` 设置为 `http://127.0.0.1:端口/w/仓库ID`，其余路径保持不变。

| 方法与路径 | 用途 |
| --- | --- |
| GET `/studio/api/repositories` | 列出仓库、连接或拉取状态及已发布的分支/SHA/代码目录；不返回 PAT |
| POST `/studio/api/repositories` | 添加 `provider,url`，GitLab 另传 `pat`；HTTP PAT 另需 `allow_http:true` |
| GET `/studio/api/repositories/{id}/branches` | 从远端获取可选择的分支 |
| POST `/studio/api/repositories/{id}/checkout` | 传 `branch`，异步拉取或更新，HTTP 202；通过目录列表读取操作状态 |
| POST `/studio/api/repositories/{id}/pat` | 传新 `pat` 替换凭据；已有值不回显 |

仓库选择由请求地址确定，不修改全局活动仓库。无前缀旧入口始终绑定本进程启动仓库；显式未知仓库不回退。其他仓库的任务 ID 不能在当前作用域读取、取消、恢复、订阅或导出。A2A、ANP、OpenAPI、n8n 和集成调用使用相同仓库前缀，发现文档中的调用与结果链接也保留此前缀。

新任务由服务写入仓库身份、分支与固定提交，不接受客户端用这些字段更换执行空间。旧任务没有记录分支时保持未知。完整配置与凭据边界见[仓库管理](REPOSITORIES.md)。

## 模型服务与研究选模

模型设置通过 Studio 根地址访问，同一状态目录下的仓库共用已保存的连接。研究提交仍走当前仓库路径。以下请求都返回 JSON。

| 方法与路径 | 请求与结果 |
| --- | --- |
| GET `/studio/api/model-services` | 返回 `presets,connections`。连接有 `id,version,name,preset,protocol,models,enabled,checked_at,error` 以及公开地址。Key 只在设置时写入。 |
| POST `/studio/api/model-services/endpoints` | 传 `preset,protocol`，可覆盖 `base_url,directory_path`。返回目录地址 `directory_url` 和生成地址 `url`，在本地解析。 |
| POST `/studio/api/model-services/discover` | 在上述字段外传 `name,key`，编辑已有连接还传 `id,version`。同源可省略已有 Key。返回临时 `draft` 和 `models`。每个模型包含 `id,levels,default,unavailable`，草稿有效期 30 分钟。 |
| POST `/studio/api/model-services/save` | 传 `draft,enabled` 保存已获取的配置；只改勾选可传 `id,version,enabled`。返回新连接版本。 |
| POST `/studio/api/model-services/refresh` | 传 `id,version`。清单更新后保留仍可用的勾选。刷新失败返回错误，读回连接可见失败原因和上次成功清单。发生版本冲突时重新读取连接。 |

`preset` 可选 `deepseek/openai/custom`，`protocol` 可选 `chat/responses/messages`。ChatGPT 预设拒绝 `messages`。例如从 overview 的 `model_services` 读到连接后，向本仓库 `POST /studio/api/runs` 提交：

```json
{"kind":"research","question":"最近一次提交修改了什么？","backend":"provider","connection_id":"填入连接 ID","connection_version":1,"model":"deepseek-flash","effort":"max"}
```

`connection_version` 可选，工作台发送当前版本以识别过期选择。省略等级时采用该模型的工作台默认值，没有默认值则省略上游参数。任务的 `request.selection` 固定了连接、生成地址、协议、模型与等级。完成后 `result.models` 汇总接口实际报告的模型 ID，`result.usage` 汇总模型步骤的输入与输出 token。具体地址和等级见[工作台模型服务](MODEL_PROVIDERS.md)。

## 一次可复跑的研究

在同一终端执行。将 BASE 的端口改为实际值。任务初次提交返回 HTTP 202；流中的 `trace` 为逐步事件，`done` 会给出终态。

```sh
BASE=http://127.0.0.1:8765
RID=$(curl -fsS -H 'Content-Type: application/json' \
  -d '{"kind":"research","mode":"react","backend":"local","question":"查找本仓库的 Git 提交证据"}' \
  "$BASE/studio/api/runs" | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')
curl -fsSN "$BASE/studio/api/runs/$RID/stream"
curl -fsS "$BASE/studio/api/runs/$RID" | python3 -c \
  'import sys,json; r=json.load(sys.stdin); print(r["status"],r["error"]); assert r["status"]=="completed"; print(r["result"]["citations"])'
curl -fsS "$BASE/studio/api/runs/$RID/export"
```

任务 ID 是 32 位小写十六进制。断线后可携带 `Last-Event-ID` 请求头，或在 `events` / `stream` 加 `?after=上次序号`。前端 SSE 是 Studio 自身的接口。A2A 的能力由其 Agent Card 单独声明。

### 任务字段

| 类型 | 请求示例要点 | 结果 |
| --- | --- | --- |
| research | `question` 必填；`mode` 可从 overview.modes 读取；`backend` 为 local、openai 或 provider；`budget` 为 600–18000 字符。可选 `web:true` 开启论文检索，`parent` 传已完成任务 ID | 报告、引用、来源与运行用量。省略 backend 与 connection_id 时默认 openai |
| workflow | `kind:"research",mode:"workflow",graph:{name,nodes,edges}`；可直接用 overview.default_graph | 经 DAG 类型校验后按拓扑顺序执行；节点事件记录输入和产物 |
| training | `kind:"training",backend:"local",seed:17`；种子 0–99999 | 初始/SFT/GRPO 指标、留出集、权重文件名；完成后用 predict 读取 |
| eval | `kind:"eval",backend:"local"`；OpenAI 会增加在线工具选择；另用 `profile:"bfcl",backend:"openai"` 运行三道固定样本 | 逐题期望、实际和通过状态 |

### Studio HTTP 速查

下表省略前缀 `/studio/api`。`runs/{id}/cancel` 和 `resume` 应以随后读回的状态确认效果。

| 方法与路径 | 字段 / 用途 |
| --- | --- |
| GET `/overview` | repo、head、index、configured、model、已启用的连接及模型 `model_services`、可选模式 ID 列表 `modes`、这些 ID 对应的显示名称 `mode_labels`、最近任务、工具和默认图 |
| POST `/runs`；GET `/runs/{id}` | 创建和读取任务；状态在 `status`，失败说明在 `error` |
| GET `/runs/{id}/events`、`/stream`、`/export` | 分别为 JSON 事件、SSE 与 Markdown 下载；后两项也使用完整的 `/runs/{id}/…` 路径 |
| POST `/runs/{id}/cancel`、`/runs/{id}/resume` | 传 `{}`；恢复 failed、interrupted 或 cancelled 的原任务 |
| POST `/runs/{id}/predict` | `{"text":"please inspect commit then act"}`；已完成训练的两步动作、tokens 和注意力矩阵 |
| GET `/search?q=…`、GET/POST `/documents`、POST `/reindex` | search 返回原文片段；上传使用 `title,body`；reindex 读取当前提交。长行的多个片段有各自的 `id`，`source` 保留同一原始行号 |
| GET/POST `/memories` | 写入 `kind,body`，类型为 episodic、semantic、procedural；此入口作用于 workspace |
| GET/POST `/graphs` | 图使用 `name,nodes,edges`；节点为 `{id,op}`，边为两个节点名的数组。合法算子见 overview.operators |
| POST `/gaia-grade`、POST `/compare` | 前者传 `truth,predictions` 两段 JSONL 文本，字段分别是 task_id + Final answer / model_answer。后者传 `first,second` 两个同题已完成研究的 ID，会调用真实模型两次 |
| POST `/mcp-probe`、POST `/agents` | 前者传 `{}` 实测 stdio；后者传 `id,name,url` 登记本地发现目录 |

GET `/studio/api/runs` 返回与 overview.runs 一致的前 80 条任务摘要。附加 `?before=<上一页末条任务 ID>` 按创建顺序读取更早的至多 80 条，结果不含游标本身。空数组表示已到底，未知或其他仓库的 ID 返回 404。

旅行规划和赛博小镇已停用。旧的旅行 A2A、内置发现地址与小镇 HTTP 路由已移除，MCP 只注册 `search_sources`、`commit_history` 和 `trace_target`。创建或恢复旅行任务返回 400，历史任务仍可读取、查看事件和导出。

恢复尝试启动时，事件流追加 `run.resumed`。事件的 `data.kind` 是原任务类型。研究的 `data.replay` 为 `matching_checkpoints`，实际命中的步骤另发 `checkpoint.replay`。训练和评测的 `data.replay` 为 `from_start`。只被受理或在排队中取消的恢复尝试没有这条开始事件。

新本地研究结果可包含 `excerpts`，以来源 ID 为键，每项的 `text` 是原句，`start` 是其在对应 `sources[].body` 中的 Unicode 码点偏移（从零开始）。缺少该键的旧报告继续使用保存的来源正文。最近提交问题在工具回传和写作时优先保留时间顺序位于末尾的记录。研究工具 `changed_documents(count)` 读取固定 HEAD 起 1–12 次第一父链提交，汇总 .md、.rst、.txt、.adoc 路径，过滤隐藏路径及索引排除的敏感文件名。它只读路径，不读取变更正文。浅克隆须先补齐历史，避免把边界提交中的现有文件误判为新增。长清单可展开保存的来源核对。

`GET /studio/api/documents?inventory=1` 在同一次工作区快照中返回 `repo,branch,index,documents`。索引元数据含 `sha,paths,files,chunks`；未带该参数的清单仍为逐切片元数据数组。旧索引在下次访问时重建。

Git 调查另用 `/git` 与 `/api/…`。它的会话 ID、乐观版本号和 `complete` 状态属于 Git 引擎，Studio 使用 `completed`。通过 CLI 打开 Studio 内的 Git 调查时，两者须指向同一个 Studio 子目录。[Git 调查指南](GIT_AGENT.md) · [路径与数据布局](MIGRATION.md)

Git 调查台用 `GET /api/compare/commits` 列出当前第一父链最近 64 个提交，从新到旧；`POST /api/compare` 接受 `base,head,path` 和可选的 `pointer`。两端提交号在该仓库内解析，缩写至少四位。返回 `status`（`same`、`changed` 或 `unknown`）以及 `base,head` 各自的完整 SHA、类型、展示文字和可读原文。纯文本变化另带 `diff,truncated`。受管仓库使用相同的 `/w/<仓库ID>` 前缀。


工作线程的 `run.completed`、`run.failed` 或 `run.cancelled` 与该次收尾的状态和产物一起提交。已收到完成事件时再取消，读回仍为已完成。已受理的取消先于收尾提交时，该次收尾记录取消。恢复同一 ID 后，旧尝试的终态事件仍可查阅。

## 版本影响分析

以下接口在 Git 调查台和 Studio 共用。受管仓库加同一仓库的 `/w/<仓库ID>` 前缀。

- `GET /api/impact/refs` 返回 `{name,sha}` 数组。只列本地分支、远程跟踪分支和可解析到提交的标签，名称保留完整 Git 前缀。近期提交沿用 `GET /api/compare/commits`。
- `POST /api/impact` 传 `{"base":"<A 提交号>","head":"<B 提交号>"}`。仅接受当前对象库的唯一十六进制提交号，至少四位。版本无效返回 400。返回完整 `base,head`、按路径变更类型统计的 `counts`、全局限制 `warnings` 与 `files`。每项含 `path,status,lines,commits,limits,comparable` 和规则推断的 `module,kind,callers`，有可读证据时另有 `advice`。行号从 1 起。提交的 `side` 表示仅 A 或仅 B 可达，调用线索来自 B。
- 树清单原始输出上限 2,000,000 字节，超限返回错误。清单显示前 500 个路径，最多检查其中 40 个文件的变更行，优先代码、配置和 SQL。自动摘录和调用线索跳过资料索引排除的隐藏或敏感路径。每次 Git 读取上限 5 秒，开始关联提交 12 秒后不再发起新文件或调用分析。每端最多检查 200 条独有提交，每路径每侧最多展示 5 条。每文件只检查前 32 KiB 差异，每端最多摘录 5 行、每行 200 字符。每文件最多取 5 个发生签名变化的函数名，在 B 端扫描前 256000 字节匹配，最多展示 5 条调用线索。缺少匹配不能证明没有影响。

## MCP、A2A 与低代码消费者

**MCP。** 协议客户端启动 Python 子进程，通过 stdin/stdout 通信。自建客户端需传绝对解释器、仓库及状态目录，并将工作目录设为 Studio 代码根目录。命令中的 `--state` 指 MCP 直接使用的数据库目录；需要共用 Studio 资料时传该仓库的 Studio 子目录，本地仓库为十二位路径哈希，受管仓库为稳定仓库 ID。受管仓库的 `--repo` 使用固定的 `objects.git`，并传入任务保存的 `--head`；可附加 `--repository-id` 和 `--branch`，不能用裸库默认 HEAD 推测选择的分支。内置 probe 自动使用当前工作区和已发布 SHA，完成初始化、工具/资源/提示列表和一次 commit_history 调用。

`POST /studio/api/mcp-probe` 从打开 stdio 到工具返回共用 20 秒截止时间。超时后先清理子进程，再返回 HTTP 504 和带重试提示的 `error`。Linux 上，MCP SDK 1.30.0 在关闭 stdin 后最多等待 2 秒，再给 SIGTERM 2 秒的退出时间，必要时发送 SIGKILL 并回收。提前断开 HTTP 连接也会执行这套截止和清理流程。

```sh
curl -fsS -H 'Content-Type: application/json' -d '{}' "$BASE/studio/api/mcp-probe" |
  python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["protocol"],r["tools"]); assert "commit_history" in r["tools"] and "strata://workspace" in r["resources"]'
```

**A2A。** 客户端从 `GET /.well-known/agent-card.json` 发现默认研究服务。研究使用 `POST /a2a/research`，采用 v0.3 JSON-RPC。请求示例中的 messageId 在本 agent 内用于去重，重复执行会取得原任务；新问题需生成新 messageId。顶层 JSON-RPC id 仅用来对应本次请求。

```sh
curl -fsS -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0","id":"rpc-1","method":"message/send",
  "params":{"message":{"kind":"message","role":"user","messageId":"handoff-evidence-1",
  "parts":[{"kind":"text","text":"解释研究 Agent 怎样保留证据"}]},
  "configuration":{"blocking":true}}}' "$BASE/a2a/research"
.venv/bin/python tests/protocol_client.py "$BASE"
```

用返回的 `result.id` 作为 `tasks/get` 的 `params.id`。blocking 默认等待最多约 75 秒，之后可查询任务；按 JSON-RPC 的 `error` 或 `result.status.state` 判断。内置适配器提交 local 任务，卡片声明不支持 A2A 推送与流式。独立 SDK 0.3.26 的验收脚本会检查发现、已完成任务、artifact 和按 ID 回读。[A2A 实现](../strata/studio/protocols.py) · [独立客户端](../tests/protocol_client.py)

任务和消息映射都保存成功后才开始投递。客户端丢失响应后可沿用原 `messageId` 重试。线程池拒绝投递时，原任务记录为 `failed`；服务若在提交后、执行前退出，重启后原任务为 `interrupted`。两种情况均可在 Studio 按原 ID 恢复。

**ANP 发现。** `GET /.well-known/agent-descriptions` 列出内置与登记过的服务；`GET /agents/{id}/ad.json` 返回 JSON-LD 描述。`GET /agents/research/card.json` 返回研究服务的 A2A 卡片。当前范围是本地描述、登记与发现。

**低代码。** `GET /integrations/openapi.json` 与 `GET /integrations/n8n.json` 返回基于本次 Host 生成的定义。n8n 文件包含手动触发器与 HTTP 请求，导入后按实际本机地址运行。`POST /integrations/research` 接受 `question` 和可选 backend，默认 local，走 ReAct，最多同步等待约 90 秒；调用方读 `status`，若仍在处理则轮询 `result_url`。成功响应带 `id,status,answer,citations`，实现还返回 `error,result_url`。Dify/Coze 可取用 OpenAPI 定义，云平台与容器内的 localhost 指向其自身。[导出实现](../strata/studio/integrations.py)

无效 JSON 或字段优先查 400；Host/Origin 拒绝查 403；工作区内查不到路径或 ID 查 404；请求体大小和内容类型分别查 413、415。任务已接收后失败会出现在任务记录中，轮询请求本身可以返回 HTTP 200。
