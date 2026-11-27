# 可复验的交付证据

| 项目 | 已观察到的结果 | 复跑位置 |
| --- | --- | --- |
| OpenAI | 官方模型列表包含 gpt-6.1-terra，真实 Responses 会话以 high 强度返回原生函数调用，工具结果回传后生成带引文报告 | 本机研究台，选择 ReAct 与 Terra |
| 自仓库调查 | trace_target 检出版本字段由不存在变为存在，首次出现于 b1ef1b75；打开旧版 Git 证据接口也返回同一提交 | [原始提交](https://github.com/glimjoe/strata-agent-studio/commit/b1ef1b75dbb81e6a344ab9716ce7536c9ae29980) 与公开回放 |
| 实际训练 | 固定 seed 17 的一次 Mac CPU 运行中，同一留出集依次命中 0/24、14/24、16/24。重新加载本地权重能产生两步动作 | 训练与评测 → 运行 SFT → GRPO；代码见 training.py |
| BFCL | Terra 在固定版本的 simple_python_0 至 simple_python_2 上通过本项目的函数名/参数匹配 3/3 | 训练与评测 → 实测 BFCL 三题。这是样本结果，完整官方排行榜未执行 |
| 旅行 | 成都实时样例共取得 30 个带坐标地点、天气预报和 4 个住宿候选，按约束选出当日 3 个地点。外部数据会变化 | 旅行规划选择实时来源，城市填 Chengdu |
| 协议 | 一个官方 MCP 客户端完成 initialize、list_tools 与三次旅行工具调用；独立 A2A Python SDK 能从 Agent Card 发现端点，解析 task、artifact 并按 ID 再查询 | 协议中心；额外安装 a2a-sdk 0.3.x 后可运行 tests/protocol_client.py 加本机地址 |
| 独立 SDK | LangGraph 条件图、AutoGen 轮转消息、AgentScope 消息广播、CAMEL 双角色分别在真实 SDK 上运行 | tests/test_research_extras.py；后两者使用 scripts/framework_envs.py 安装独立环境 |
| 恢复与盲评 | AgentScope 的一次真实 Terra 研究遇到 TLS 错误，从同一任务恢复后完成。对该报告与 CAMEL 的同题报告交换 A/B 顺序，两次 Terra 评审选择同一份 | 研究记录的恢复按钮、训练与评测中的双向盲评 |
| 浏览器 | 真实 Chrome 操作研究、SSE、工作流执行、资料导入、旅行 MCP、居民对话、评测、训练权重预测、协议中心和移动宽度 | node tests/browser.mjs --studio |
| 公开页面 | 浏览器只读取公开的精选样例 JSON。运行中的模型、SQLite 和私钥留在用户机器上 | [GitHub Pages](https://glimjoe.github.io/strata-agent-studio/) |

GAIA 提供评分格式兼容性，仅用自建输入验证了数字、列表和文本归一化，未分发或评测受限官方题集。低代码导出提供工作流与工具定义，当前验收覆盖本机 HTTP 连接；上线具体 Dify、Coze 或 n8n 实例需要该实例的网络可达性和权限。
