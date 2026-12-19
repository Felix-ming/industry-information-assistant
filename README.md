# Industry Information Assistant

AI 行业信息深度研究助手，面向行业研究、招投标分析和数据问答场景，提供多 Agent 深度研究、Text2SQL、RAG 检索与可视化报告能力。

## 功能特性

- 多 Agent 深度研究：将复杂研究任务拆解为架构、侦察、数据分析、写作和评审等角色，形成“规划 → 检索 → 分析 → 生成”的研究闭环。
- Text2SQL：支持自然语言查询行业数据库，包含安全 SQL 校验和危险语句拦截。
- RAG 检索：基于 Milvus 向量检索和 Elasticsearch，支持文档解析、知识问答和引用来源。
- 行业数据能力：接入招投标信息、新闻采集、政策搜索和图表生成。
- 可视化：支持市场规模、增长趋势和政策目标等图表输出。
- 一键部署：通过 Docker Compose 启动 PostgreSQL、Redis、Milvus、Elasticsearch、MinIO 和 etcd。

## 技术栈

| 层级 | 技术 |
|---|---|
| 后端 | Python 3.10+、FastAPI |
| 前端 | Node.js 18+、React、Vite |
| 数据库 | PostgreSQL |
| 缓存 | Redis |
| 向量检索 | Milvus |
| 全文检索 | Elasticsearch |
| 对象存储 | MinIO |
| LLM / Embedding | 阿里云百炼 DashScope |
| 搜索 | 博查搜索、Serper |
| 文档解析 | 阿里云 DocMind |

## 快速开始

### 1. 启动基础服务

```bash
./start-services.sh start
# 或
docker compose up -d
```

### 2. 配置环境变量

```bash
cd backend
cp .env.example .env
```

至少配置：

```env
DASHSCOPE_API_KEY=your-dashscope-api-key
BOCHA_API_KEY=your-bocha-api-key
```

### 3. 启动后端

```bash
cd backend
pip install -r requirements.txt
python app/app_main.py
```

### 4. 启动前端

```bash
cd frontend
npm install --legacy-peer-deps
npm run dev
```

## 项目结构

```text
backend/app
├── router/                 # API 路由
├── service/                # 业务服务
│   ├── deep_research_v2/   # 多 Agent 深度研究
│   ├── text2sql_service.py # 自然语言查库
│   ├── retrieval_service.py
│   ├── milvus_service.py
│   └── ...
├── core/                   # 数据库、Redis、安全
├── models/                 # 数据模型
└── schemas/                # 请求/响应模型
frontend/src                # React 前端
docker/                     # Docker 初始化与配置
```

## 测试

Text2SQL 小样本测试结果：

- 安全 SQL 校验通过率：100%
- 危险 SQL 拦截率：100%
- 执行成功率：100%

> 当前样本量较小，正式使用前建议扩大测试集。

## 说明

本项目为学习与实践项目，用于展示多 Agent、RAG、Text2SQL 和行业数据应用能力，不保证生产级可用。
