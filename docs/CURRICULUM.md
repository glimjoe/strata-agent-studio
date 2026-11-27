# Hello-Agents 能力对照

这里按 Datawhale 主教材的 16 章组织验收。理论章节以本项目能观察到的工程行为作例子；平台章节列出实际运行的 SDK 或交换格式。教材、社区文章、外部 SaaS 和本地程序各有独立版本。[课程目录](https://github.com/datawhalechina/hello-agents#-内容导航)

| 章 | Studio 的实现 | 怎样复核 |
| --- | --- | --- |
| 1 · 智能体 | 感知问题、选择工具、接收观察、产生下一动作与终止状态 | 在 ReAct 轨迹中打开 tool.call、tool.result 和后续 model.result |
| 2 · 发展脉络 | 以同一个问题比较符号规则、检索与模型驱动决策 | 同题分别选择本地策略和 OpenAI，比较动作和回答 |
| 3 · 语言模型 | 指令、结构化输出、原生函数调用、高推理强度；训练器包含因果掩码、多头注意力与位置嵌入 | 用训练检查点预测，查看第一层的因果注意力矩阵；核对 Responses 请求的模型名与 token 用量 |
| 4 · 经典范式 | ReAct、Plan-and-Solve、Reflection 与直接回答 | 比较计划分解、工具往返与审稿修订事件 |
| 5 · 低代码 | 可编辑的类型化 DAG；导出 n8n 工作流以及 Dify/Coze 可使用的 OpenAPI 定义 | 在协议中心下载文件；在工作流中连接节点并运行。外部商业平台的账户配置和部署独立进行 |
| 6 · 多智能体框架 | LangGraph StateGraph 条件边、AutoGen RoundRobinGroupChat、AgentScope MsgHub 和 CAMEL RolePlaying 双角色交互 | 用研究台策略菜单切换，打开 framework.completed 与角色消息 |
| 7 · 框架开发 | 可调用能力目录、模型适配器、工作区租约、任务协调器、SSE、持久化检查点 | 取消、恢复同一个研究 ID，观察 checkpoint.replay |
| 8 · 记忆与检索 | 工作、情景、语义和程序记忆；切片、BM25、截断 SVD/LSA、倒数排名融合 | 导入独有词汇的文本，检索并打开包含该词的原文；更新同名资料后再查 |
| 9 · 上下文 | 有长度预算的证据与记忆、来源多样性、父任务摘要、有界工具循环 | 查看 context.packed 中实际送入写作的 ID 和长度 |
| 10 · 通信协议 | MCP 官方 SDK 的 stdio 工具、资源和提示；A2A v0.3 JSON-RPC 任务；ANP 本地 JSON-LD 描述/登记/发现 | 协议中心走真实端点。ANP 使用发现子集，跨域 DID 身份、加密网络和支付不在此适配器内 |
| 11 · Agentic RL | 小型自回归 Transformer 在两步工具环境上进行 SFT 和 GRPO；分组采样、组内优势、裁剪与参考策略 KL 约束 | 用相同种子复跑，检查留出集、每阶段指标、权重文件与从检查点预测的动作。Terra 的权重由 OpenAI 托管 |
| 12 · 性能评估 | 固定本地任务、在线工具选择、三个公开 BFCL 样本、GAIA 格式本地评分、交换位置的 LLM 双盲评审 | 每例都有预期和实际结果。BFCL 使用项目参数匹配器；GAIA 不随项目分发受限题库 |
| 13 · 智能旅行 | 景点、天气、住宿三类专长共用同一个 MCP 会话，规划器处理预算、路线与缺失报价 | 查看 MCP 协商、三个工具的参数与输出，切换实时来源和离线情景 |
| 14 · 深度研究 | 多角色分题、并行检索、去重、审稿意见触发补查、报告与引文，Crossref 文献来源可选 | 比较规划任务、各研究员的交接信息、实际纳入的证据与最终 DOI |
| 15 · 赛博小镇 | 浏览器二维场景、时钟与行动调度、持久居民状态、相遇、关系和有记忆的对话 | 跨页面刷新继续对话，核对召回的记录和好感度变化 |
| 16 · 毕业作品 | 本地工作台、GitHub 源码、自仓库调查、训练与评测、面试材料 | 克隆公开仓库，用命令行和浏览器重新验收 |

## 实现取舍

本地检索模型在当前语料上拟合。小语料可以直接审计词项权重和相似度；更大仓库需要增量分片与独立向量索引。索引最多读取 100 个受支持的 Git 文本文件，JSON、Markdown 和源码都绑定具体提交。知识来源可信度和语义蕴含需要人工或审稿模型判断。

训练实验测量的是在留出措辞组合上的工具路由和核验动作。实验不需要 GPU，也不代表在 GSM8K、GAIA 或任何官方排行榜取得相同成绩。训练后的 checkpoint 能在工作台加载并推断，数值可在不同 CPU 和 PyTorch 版本间波动。

外部数据按需请求。学术工具读取 Crossref 题录及其提供的摘要；行程工具使用 Open-Meteo、Wikipedia 和 OpenStreetMap。目的地介绍、天气时间窗、缺失报价及资料来源均应在结果中检查。

[OpenAI Responses 与工具调用](https://developers.openai.com/api/docs/guides/function-calling) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [A2A v0.3](https://a2a-protocol.org/v0.3.0/specification/) · [ANP 发现](https://agent-network-protocol.com/guide/) · [BFCL](https://gorilla.cs.berkeley.edu/blogs/8_berkeley_function_calling_leaderboard.html) · [GAIA 数据条件](https://huggingface.co/datasets/gaia-benchmark/GAIA)
