# 工作台模型服务

在工作台提问框右下角打开「模型」，可添加 DeepSeek、ChatGPT（OpenAI API）或自定义服务。账号可见的模型由该连接的目录决定，勾选并保存后才能用于提问、追问和工作流研究。

## 从填 Key 到第一次提问

1. 在工作台提问框右下角打开「模型 → 管理模型服务」，点击「添加服务」。可选 DeepSeek、ChatGPT 或自定义服务。每条连接有独立的显示名、接口格式、基础地址和 Key。预设自动填入官方地址，允许覆盖。自定义服务填写自己的名字和地址，从支持的接口格式中选择一种。
2. 例如，选择「DeepSeek → Claude 风格」，保留默认地址，填写 **DeepSeek API Key**，点击「获取模型」。由 Studio 服务端向这条连接的模型目录发起请求，只发送鉴权所需信息。这一步不发送研究问题，也不发起生成请求。
3. 在返回的目录中勾选 `deepseek-flash`，点击「保存」。再次打开右下角，可看到「DeepSeek · deepseek-flash」，选中后默认显示 `max`。再添加 ChatGPT、勾选 `gpt-6.1-terra`，切到它时显示 `high`。两个默认值分别属于各自模型；用户上次明确选择的有效等级优先。
4. 从右下角选择「本地检索」可继续离线提问。桌面和手机共用提问框底部的模型入口，390px 屏宽时在面板内分两步选模型、选等级。「研究选项」继续控制策略与论文检索，界面只保留一处可操作的模型选择。

服务连接由同一 Studio 状态目录下的各仓库共用。可同时保留「DeepSeek 官方 · OpenAI」与「DeepSeek 官方 · Claude」或多个自建网关的连接，菜单按连接名分组，身份使用连接 ID 加模型 ID。同一模型名来自不同地址时可以分辨。首次只有本地项时提供「添加服务」入口；预设模型在获取成功后可预勾选，须经用户保存才进入菜单。刷新、重启继续使用已保存的勾选；浏览器按仓库记住上次选择和各模型的等级，另一个标签页已开始的任务继续使用提交时的设置。

目录较长时，可在「获取模型」后的筛选框输入部分名称或模型 ID，例如输入 `flash`。英文匹配忽略大小写，换关键词后可以继续勾选，保存时会一起保留之前勾选的模型。工作台右下角的模型列表也可以按服务名称筛选。输入关键词只缩小选项范围，选中新模型后才会切换本次提问使用的模型。

## 服务地址与协议

下表是预设连接的完整请求位置。工作台用「OpenAI 风格」与「Claude 风格」作用户可读名称，设置页同时写明具体 API，便于接入只实现一种格式的代理。

| 连接 | 默认基础地址 | 获取模型 | 生成与工具调用 | 工作台首次选择 |
| --- | --- | --- | --- | --- |
| ChatGPT（OpenAI API） | `https://api.openai.com/v1` | `GET /v1/models` | 仅 OpenAI 风格。Terra 用 `POST /v1/responses` | `gpt-6.1-terra` · `high` |
| DeepSeek · OpenAI 风格 | `https://api.deepseek.com` | `GET /models` | 默认 `POST /chat/completions`，也可显式选择 `POST /responses` | `deepseek-flash` · `max` |
| DeepSeek · Claude 风格 | `https://api.deepseek.com/anthropic` | 官方预设同域 `GET /models` | `POST /anthropic/v1/messages` | `deepseek-flash` · `max` |

ChatGPT 预设的前端菜单和服务端校验都只接受 OpenAI 风格；使用 OpenAI API Key。Terra 的工具调用要求 Responses API。DeepSeek 的 Claude 风格复用 Anthropic Messages 的请求格式，账单、Key 和实际模型仍归 DeepSeek。表中的基础地址来自厂商文档，DeepSeek 两个预设共用其公开模型目录是本项目的设计选择。[OpenAI 模型规格](https://developers.openai.com/api/docs/models/gpt-6.1-terra) · [OpenAI 模型目录](https://developers.openai.com/api/reference/resources/models/methods/list/) · [DeepSeek 官方地址](https://api-docs.deepseek.com/quick_start/pricing/) · [DeepSeek 模型目录](https://api-docs.deepseek.com/api/list-models/) · [DeepSeek Messages 兼容说明](https://api-docs.deepseek.com/guides/anthropic_api/) · [DeepSeek Responses 兼容说明](https://api-docs.deepseek.com/guides/responses_api/)

自定义服务可选 OpenAI Responses、OpenAI Chat Completions 或 Claude Messages。远程服务使用 HTTPS，本机回环服务也可使用 HTTP。基础地址保留其网关路径前缀，拼接时处理结尾斜杠和已有的 `/v1`。例如 OpenAI 风格填 `https://gateway.example/team/v1`，请求目录位于 `/team/v1/models`。Claude 风格填 `https://gateway.example/team`，默认请求 `/team/v1/models` 和 `/team/v1/messages`，支持目录分页。代理另设目录时允许覆盖同源目录路径。设置页在发送 Key 前展示解析后的目录地址和调用地址。覆盖官方地址后，两条请求都使用新服务；连接改域须为新域填写 Key，带认证请求禁止跨域重定向。[Claude 模型目录](https://platform.claude.com/docs/en/api/models/list)

## 思考等级如何确定

| 模型 | 可选项 | 发送给所选接口的参数 |
| --- | --- | --- |
| DeepSeek `deepseek-flash` | 开启思考后为 `low`、`high`、`max`，工作台默认 `max`。「关闭思考」单列。 | Chat Completions 开启时用 `reasoning_effort`，关闭时用 `thinking.type=disabled` 并省略等级；Responses 用 `reasoning.effort`；Messages 开启思考用 `thinking.type=enabled` 与 `output_config.effort`，关闭用 `thinking.type=disabled` 并省略等级。 |
| ChatGPT `gpt-6.1-terra` | `none`、`low`、`medium`、`high`、`xhigh`、`max`，工作台默认 `high`。 | Responses 用 `reasoning.effort`，界面将 `none` 显示为「关闭思考」。 |

这两项工作台默认值由产品指定。DeepSeek Flash 官方目录示例的默认等级为 `high`，Terra 官方默认等级为 `medium`。DeepSeek 为兼容接受的别名不重复列作独立档位。[DeepSeek 思考模式](https://api-docs.deepseek.com/guides/thinking_mode/) · [DeepSeek 目录字段](https://api-docs.deepseek.com/api/list-models/) · [OpenAI Terra 规格](https://developers.openai.com/api/docs/models/gpt-6.1-terra)

获取目录决定**这把 Key 能看到哪些模型**。DeepSeek 返回 `effort.supported_levels` 时，按该模型返回的等级和协议能力显示；可选字段缺失时查询已核实的官方模型规格。OpenAI 的模型目录主要给出 ID 等基本信息，等级从与具体模型 ID 对应的官方规格取得。兼容网关可以收窄官方能力，不能用别名或名称前缀替模型承诺等级。已知的非生成模型（如 embedding）在目录标明用途，不供提问使用。可用于研究、但缺少可靠等级资料的自定义模型仍可勾选，只显示「服务默认」，请求省略推理参数。Messages 目录给出逐档能力时也会用它收窄可选项。工作台和提交接口使用同一份能力判定。[Claude 模型目录](https://platform.claude.com/docs/en/api/models/list) · [OpenAI 部署与模型能力](https://developers.openai.com/api/docs/guides/deployment-checklist)

目录刷新失败保留上次成功的清单及勾选，标明更新时间和失败原因。认证失效提示更换 Key，成功返回空目录则明确提示当前 Key 未返回模型。成功刷新后，已撤回的模型或等级标为不可用，提示重新选择。默认模型未在该 Key 的目录中时，由用户从实际可用项选择。保存勾选与换模均不触发试聊或自动切换服务。

## 任务提交后如何核对

提问时确定连接、协议、生成地址、模型 ID 和思考等级。运行中切换工作台选项，只影响下次提交。结果页标题下显示提交时的选择，展开「查看执行过程」可看到服务返回的模型标识、记录的输入和输出 token 数。Markdown 导出保留这些信息。代理可能把一个公开模型名映射到另一个部署名，两者可以不同；服务未报告模型标识时显示「未提供」。

恢复同一任务时沿用原选择，模型检查点也包含这组选择。同一生成地址和协议下可以更换 Key。连接改为另一个生成地址、协议或预设后，原任务会提示如何恢复，不会自动发往新服务。已完成的答案和出处保存在任务所属仓库，可直接回看。恢复时复用检查点会带入已有用量，报告中的 token 数用于复核研究过程，账单以服务商为准。

工作台模型选择用于研究、追问和工作流。启动时配置的 OpenAI 连接仍供已有调用及旅行、小镇和评测使用。旧任务由原入口读取和恢复。[配置参考](CONFIGURATION.md#openai-凭据与模型) · [请求字段](INTERFACES.md#模型服务与研究选模)

## 实现与验收

- 服务预设在一处声明允许的格式和默认地址，模型目录、勾选与等级由服务端统一校验。支持现有格式的自建网关可直接在页面添加。[模型目录与预设](../strata/studio/providers.py)
- 三种消息格式各有一个适配器，负责工具调用与结果配对、多轮上下文和结构化回答。研究模式共用同一套工具和引文校验。兼容端点可以按提示生成 JSON，返回结构仍在本地校验。[Responses](../strata/studio/model.py) · [Chat Completions 与 Messages](../strata/studio/model_protocols.py) · [研究循环](../strata/studio/research.py)
- 在项目根目录运行 `.venv/bin/python -m unittest discover -s tests -p test_model_providers.py -v`。合成服务记录每次请求的目标、认证、模型、等级和工具调用 ID，覆盖并发研究、目录刷新失败、换 Key，以及写作失败后的重启恢复。
- 运行 `node tests/browser.mjs --providers`。桌面用 Flash / max 提问，390px 手机视口用 Terra / high 追问，检查来源与报告导出。这两组验收使用本机模拟服务。真实账号的可见模型、额度与计费需要该账号独立验证。

设计依据与曾考虑的替代方案见[接入决策笔记](../.agents/notes/implemented/architecture/2026-12-01-model-provider-connections.md)。既有研究策略与工作台交互分别记录在 [Issue #6](https://github.com/glimjoe/strata-agent-studio/issues/6) 和 [Issue #16](https://github.com/glimjoe/strata-agent-studio/issues/16)。
