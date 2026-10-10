# 双项目校招冲刺学习计划 (15天可执行版)

这份计划覆盖以下两个项目，目标是让你在 15 天内达到“能讲清架构、能讲出取舍、能现场改代码”的校招面试水平。

- 项目 A：`c:\Users\zhonghaoming\Desktop\workspace\industry_information_assistant`
- 项目 B：`c:\Users\zhonghaoming\Desktop\workspace\deer-flow`

## 0. 使用说明

- 每天建议投入 5-8 小时，按“上午理解 + 下午实操 + 晚上复盘”执行。
- 每天都要产出 3 个东西：一张流程图、一段可复述话术、一次可演示操作。
- 每天结尾做 30 分钟复盘：今天学了什么、卡点在哪、明天怎么补。

## 1. 总体目标拆解

- 第 1-3 天：环境与全局架构，建立项目地图。
- 第 4-7 天：吃透行业助手的 RAG、Text2SQL、Deep Research。
- 第 8-11 天：吃透 Deer-Flow 的 Agent 编排、工具系统、沙箱/MCP。
- 第 12-13 天：做对比分析与小改造，形成“工程化观点”。
- 第 14-15 天：简历、项目讲解、模拟面试与压力问答。

---

## 📅 Day 1：双项目启动与目录地图
**目标**：两个项目都成功启动，知道入口文件和主干目录。

### 上午（项目 A）
- 阅读 `README.md`、`backend/requirements.txt`、`docker-compose.yml`。
- 确认后端入口 `backend/app/app_main.py`、前端入口 `frontend/src/App.tsx`。
- 画一张“前端 -> API Router -> Service -> DB/LLM”流程图。

### 下午（项目 B）
- 阅读 `README.md`、`backend/pyproject.toml`、`backend/langgraph.json`。
- 确认后端入口 `backend/src/gateway/app.py`、前端入口 `frontend/src/app/page.tsx`。
- 画一张“用户输入 -> LeadAgent -> Tools/Sandbox -> 输出”流程图。

### 晚上复盘
- 各用 3 分钟口述两个项目“解决什么问题、核心差异是什么”。

---

## 📅 Day 2：项目 A 请求链路与核心接口
**目标**：能完整讲出一条聊天请求在项目 A 的执行路径。

### 上午
- 跟踪 `backend/app/router/chat_router.py` 到 `backend/app/service/chat_service.py`。
- 看 `schemas` 和 `models` 对应关系，确认请求参数和响应结构。

### 下午
- 跟踪 `session_router.py`、`knowledge_router.py`、`search_router.py`。
- 记录 5 个高频接口：用途、输入、输出、依赖服务。

### 晚上复盘
- 用“接口名 + 一句话业务价值”做 5 条面试速答卡片。

---

## 📅 Day 3：项目 A 数据层与配置体系
**目标**：知道数据从哪里来、存在哪里、如何被检索。

### 上午
- 阅读 `backend/app/core/database.py`、`redis_client.py`、`security.py`。
- 阅读 `backend/app/config/llm_config.py`、`industry_config.py`。

### 下午
- 阅读 `backend/app/models/*.py`，整理实体关系（用户、会话、知识、新闻）。
- 输出一页“配置项清单”：哪些是环境变量、哪些会影响线上行为。

### 晚上复盘
- 准备问题：如果模型 Key 失效、数据库连接异常，系统会怎样降级。

---

## 📅 Day 4：项目 A 文档处理与入库流程
**目标**：掌握文档导入、解析、清洗、切片的流程细节。

### 上午
- 阅读 `backend/app/scripts/init_industry_data.py`、`seed_industry_data.py`。
- 阅读 `backend/app/service/document_service.py`、`docmind_service.py`。

### 下午
- 重点看：PDF/Word/Excel 处理差异、表格提取逻辑、异常处理。
- 输出一份“数据入库链路图”：上传 -> 解析 -> 切片 -> 向量化 -> 存储。

### 晚上复盘
- 面试回答模板：为什么切片长度这样设定，如何平衡召回和噪声。

---

## 📅 Day 5：项目 A 检索系统（RAG 核心）
**目标**：能讲清检索召回、重排、上下文拼接策略。

### 上午
- 阅读 `embedding_service.py`、`milvus_service.py`。
- 确认 Embedding 生成、向量库写入、Collection 结构。

### 下午
- 阅读 `retrieval_service.py`、`policy_search_service.py`、`web_search_service.py`。
- 拆解检索流程：查询改写 -> 多路检索 -> 去重 -> rerank -> 上下文注入。

### 晚上复盘
- 准备 3 个优化点：召回率、准确率、延迟控制。

---

## 📅 Day 6：项目 A Text2SQL 与数据库问答
**目标**：掌握自然语言到 SQL 的关键控制点。

### 上午
- 阅读 `text2sql_service.py`、`database_explorer.py`、`database_router.py`。
- 看 Schema 注入、SQL 生成、执行与异常回退。

### 下午
- 归纳安全点：只读限制、危险语句拦截、超时处理、错误重试。
- 准备一套“Text2SQL 失败恢复”话术。

### 晚上复盘
- 面试练习：让你现场解释一次复杂 Join 的生成过程。

---

## 📅 Day 7：项目 A Deep Research 多阶段推理
**目标**：能讲清图工作流如何拆解复杂问题并生成报告。

### 上午
- 阅读 `backend/app/service/deep_research_v2/graph.py`、`state.py`、`service.py`。
- 阅读 `agents/` 下 architect/scout/writer/critic 的职责。

### 下午
- 拆解状态流转：任务规划 -> 信息搜集 -> 分析汇总 -> 结果生成。
- 产出“节点职责表”：每个节点输入、输出、失败处理。

### 晚上复盘
- 录一段 5 分钟讲解：为什么这个模块适合用 Graph 而不是线性链路。

---

## 📅 Day 8：项目 B 网关、线程与消息主链路
**目标**：掌握 Deer-Flow 的 API 分层和线程管理。

### 上午
- 阅读 `backend/src/gateway/app.py` 与 `backend/src/gateway/routers/`。
- 看 threads、artifacts、models、skills、uploads 的边界。

### 下午
- 阅读 `backend/src/agents/thread_state.py` 与相关中间件。
- 搞清会话状态如何在请求间持续。

### 晚上复盘
- 准备回答：为什么要把路由层和 Agent 层明确分开。

---

## 📅 Day 9：项目 B LeadAgent 与状态机
**目标**：能讲清 Agent 的状态管理、执行循环和退出条件。

### 上午
- 阅读 `backend/src/agents/lead_agent/agent.py`、`prompt.py`。
- 梳理状态字段：输入、历史、工具调用结果、任务列表。

### 下午
- 阅读 `middlewares`：clarification、memory、title、subagent_limit 等。
- 总结“中间件链”的价值：扩展、约束、治理。

### 晚上复盘
- 输出 1 页：LeadAgent 的生命周期图。

---

## 📅 Day 10：项目 B 工具系统与子代理机制
**目标**：掌握工具注册、工具调用、子代理协作。

### 上午
- 阅读 `backend/src/tools/` 与 `backend/src/tools/builtins/`。
- 总结一个工具从定义到执行返回的完整路径。

### 下午
- 阅读 `backend/src/subagents/` 与 `builtins/`。
- 看任务分发策略：什么情况交给 bash_agent 或 general_purpose。

### 晚上复盘
- 准备回答：何时应该启用子代理，何时主代理直接处理。

---

## 📅 Day 11：项目 B Sandbox 与 MCP 扩展
**目标**：吃透最能体现工程能力的模块。

### 上午
- 阅读 `backend/src/sandbox/` 和 `backend/src/community/aio_sandbox/`。
- 理解隔离执行、文件读写、超时和错误回传。

### 下午
- 阅读 `backend/src/mcp/` 与 `backend/src/gateway/routers/mcp.py`。
- 理解 MCP 对“统一外部能力接入”的价值。

### 晚上复盘
- 准备回答：如果有恶意代码/死循环，如何限制风险。

---

## 📅 Day 12：双项目横向对比与架构取舍
**目标**：形成“高级工程师视角”的对比结论。

### 上午
- 从四个维度做对比：架构风格、状态管理、工具扩展、可运维性。
- 写出“项目 A 更适合 xx 场景，项目 B 更适合 xx 场景”。

### 下午
- 对比模型层策略：Prompt 组织、工具调用依赖、长上下文处理。
- 对比存储层策略：Milvus/PostgreSQL vs DuckDB/内存状态。

### 晚上复盘
- 输出一页表格：优点、短板、技术债、优化优先级。

---

## 📅 Day 13：做两个小改造（形成可讲成果）
**目标**：每个项目做一个可演示的小增强，提升“实战感”。

### 上午（项目 A）
- 任选一个增强：
  - 为检索增加日志维度（查询词、耗时、召回数）。
  - 为 Text2SQL 增加失败重试提示或更清晰错误信息。

### 下午（项目 B）
- 任选一个增强：
  - 给工具执行增加统一耗时统计。
  - 给子代理任务增加简单优先级策略。

### 晚上复盘
- 为每个改造准备“改前问题 -> 改后收益 -> 指标变化”。

---

## 📅 Day 14：简历重写与项目讲解稿
**目标**：把技术细节转化成可打动面试官的表达。

### 上午：简历项目重写
- 每个项目写 3 条成果，使用“动作 + 技术 + 结果”格式。
- 每条尽量有量化指标（如响应时间、准确率、稳定性提升）。

### 下午：讲解稿
- 写两份 3 分钟讲稿：
  - 业务导向版（给业务面/HR）
  - 技术导向版（给后端/算法面试官）

### 晚上复盘
- 录音回放，检查是否存在“只讲概念不讲细节”的问题。

---

## 📅 Day 15：模拟面试日（高压演练）
**目标**：在压力下稳定输出，形成最终上场状态。

### 上午：项目拷打题
- 练 10 个高频问题：
  - RAG 为什么会幻觉，如何治理。
  - LangGraph 比普通链式调用强在哪里。
  - 沙箱如何限制资源与权限。
  - Text2SQL 如何避免危险查询。

### 下午：现场演示
- 演示项目 A 的一次“检索 -> 生成”链路。
- 演示项目 B 的一次“工具调用或沙箱执行”链路。

### 晚上：最终复盘
- 形成你的“面试开场白（30 秒）+ 项目深挖（3 分钟）+ 追问扩展（2 分钟）”模板。

---

## 2. 每日固定模板（建议直接复制每天填写）

### 今日目标
- 

### 今日完成
- 

### 今日卡点
- 

### 明日改进
- 

### 今日可复述的 3 句话
- 
- 
- 

---

## 3. 校招面试速答卡（最终版）

- 你在项目 A 的核心价值：我把行业文档问答从“关键词检索”升级为“检索 + 推理 + 结构化分析”。
- 你在项目 B 的核心价值：我把单轮问答升级为“可编排、可扩展、可执行”的智能体工作流。
- 你最能体现工程能力的点：把“模型能力”通过工程化方式落到稳定系统里，包括状态管理、错误处理和安全隔离。

这 15 天执行完，你不只是“看过代码”，而是具备“可落地讲述 + 可现场演示 + 可追问深入”的校招竞争力。
