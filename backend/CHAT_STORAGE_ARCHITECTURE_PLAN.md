# Chat 会话存储架构改造技术文档

## 1. 背景与目标

当前 Chat 链路同时存在两套会话写入路径：

- `/chat/completion*` 链路写 Redis（`SessionService`）
- `/sessions/{session_id}/messages` 链路写数据库（`ChatMessage`）

这会导致：

- 同一业务请求在 Redis 和 DB 的 `session_id` 可能不一致
- 双写失败不可见，出现历史数据不完整
- 排障成本高，线上行为不可预测

本次改造目标：

- 保证会话与消息的强一致主数据
- 保持高并发场景下的低延迟响应
- 提供可观测、可回放、可恢复的工程能力

---

## 2. 总体设计原则

1. 单一真相源（Source of Truth）
   - DB 为唯一权威数据源（Session/Message）。
   - Redis 仅作为缓存和推理上下文加速层。

2. 单写路径
   - 仅后端写消息，前端不再单独调用“补写消息”接口。

3. 幂等优先
   - 每次对话请求携带 `request_id`，消息写入以 `request_id + role` 去重。

4. 异步解耦
   - 向量化、记忆总结、统计聚合等慢任务通过队列异步执行。

5. 可降级可恢复
   - Redis 不可用时可回源 DB。
   - 队列消费失败可重试，支持死信队列。

---

## 3. 目标架构

### 3.1 数据分层

- 持久层（强一致）：PostgreSQL/MySQL（当前 SQLAlchemy 体系即可）
- 缓存层（高性能）：Redis
- 异步层（解耦）：Redis Streams / RabbitMQ / Kafka（三选一）

### 3.2 接口职责

- `/chat/completion`：
  - 校验 session 是否属于当前用户
  - 在后端完成消息持久化（user + assistant）
  - SSE 流式返回内容
- `/sessions/*`：
  - 提供会话和消息查询管理能力
  - 不再承担与聊天主链路重复的写入职责

### 3.3 一致性策略

- 禁止“session 不存在就自动创建并替换 session_id”
- session 不存在时直接返回 404
- 所有写入都带幂等键，重复请求不重复落库

---

## 4. 关键数据模型建议

## 4.1 ChatMessage 表增强字段

- `request_id`：一次会话请求的唯一标识
- `sequence_no`：消息顺序号（session 内单调递增）
- `status`：`pending | streaming | completed | failed`
- `error_code` / `error_message`：失败可观测

唯一约束建议：

- `UNIQUE(session_id, request_id, role)`

用途：

- 防重放
- 防网络重试导致重复写入

## 4.2 Redis 键设计（仅缓存）

- `chat:ctx:{session_id}`：最近 N 轮上下文（List/Stream）
- `chat:session:{session_id}:meta`：轻量元数据（hash）
- 不再使用会导致歧义的独立 Redis session 主键体系

---

## 5. 请求处理时序（推荐）

1. 接收 `/chat/completion` 请求（包含 `session_id`, `request_id`, `question`）
2. DB 事务 A：
   - 校验 session
   - 插入 user message（幂等）
   - 提交
3. 读取上下文：
   - 先读 Redis 缓存
   - miss 则读 DB 并回填 Redis
4. 调用 LLM，流式输出 SSE
5. LLM 完成后 DB 事务 B：
   - 插入 assistant message（幂等）
   - 更新 session `updated_at`
6. 发送异步事件（Outbox）：
   - 记忆抽取
   - 向量化
   - 搜索索引更新
7. 返回 `[DONE]`

---

## 6. 技术选型建议

## 6.1 数据库

- 继续使用当前 SQLAlchemy + 现有数据库
- 如果还未明确生产库，优先 PostgreSQL
  - JSONB 支持更强
  - 并发事务能力更稳

## 6.2 Redis

- 保留 Redis 作为上下文缓存与热点数据加速
- 建议开启：
  - 连接池
  - 超时（connect/read/write）
  - `maxmemory-policy` 为 `allkeys-lru` 或 `volatile-lru`

## 6.3 消息队列

- 小中规模：Redis Streams（部署简单）
- 中大型：RabbitMQ（稳定且易维护）
- 超大规模：Kafka（吞吐强、生态强）

推荐起步：Redis Streams，后续按吞吐升级。

## 6.4 可观测

- 日志：结构化 JSON 日志
- 指标：Prometheus + Grafana
- 链路追踪：OpenTelemetry

关键追踪字段统一：

- `trace_id`
- `session_id`
- `request_id`
- `user_id`

---

## 7. 分阶段实施路线

## Phase 1（1~2 周）：止血与一致性

- 去掉 chat 路由中“自动替换 session_id”逻辑
- 统一后端写消息，前端停止补写
- 增加 `request_id` 幂等处理
- 增加关键日志字段

交付标准：

- Redis 与 DB 中 session 对应关系稳定
- 消息重复写入率降为 0

## Phase 2（2~3 周）：性能与弹性

- Redis 上下文缓存回填机制
- 读写路径超时、重试、熔断
- 压测并优化热点 SQL 和索引

交付标准：

- P95 响应时间可控
- Redis 故障可降级不影响主功能

## Phase 3（2~4 周）：异步化与平台化

- 上线 Outbox + 消费者
- 记忆/向量化异步解耦
- 死信队列和重试策略

交付标准：

- 慢任务不阻塞聊天主链路
- 异步任务失败可追踪可重放

---

## 8. 风险与对策

- 兼容风险：旧前端仍补写消息
  - 对策：后端幂等 + 灰度开关

- 数据迁移风险：历史 Redis 上下文丢失
  - 对策：以 DB 回源补齐缓存

- 并发风险：重复请求导致重复消息
  - 对策：唯一约束 + 幂等键

---

## 9. 验收指标（SLO 建议）

- 一致性：
  - 会话主键不一致事件数 = 0
  - 消息重复写入率 < 0.01%

- 性能：
  - `/chat/completion` 首 token 延迟 P95 < 1.5s
  - SSE 中断率 < 0.5%

- 可用性：
  - 聊天主链路可用性 >= 99.9%
  - Redis 故障时服务降级可用

---

## 10. 与现有代码的落点映射

- 需要优先调整：
  - `backend/app/router/chat_router.py`
  - `backend/app/service/chat_service.py`
  - `backend/app/router/session_router.py`
  - `backend/app/service/session_service.py`

改造原则：

- 聊天主链路只认 DB session_id
- Redis 只做缓存，不做主会话事实来源
- 幂等与可观测先行

