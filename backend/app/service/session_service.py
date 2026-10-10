# Copyright © 2026 深圳市深维智见教育科技有限公司 版权所有
# 未经授权，禁止转售或仿制。

import json
import os
import time
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
import redis
import tiktoken
from sqlalchemy.orm import Session
from models.chat import ChatSession, ChatMessage

class SessionService:
    """会话服务，用于管理聊天历史记录"""
    
    def __init__(self, db: Optional[Session] = None):
        """初始化会话服务"""
        redis_host = os.environ.get("REDIS_HOST", "redis")
        redis_port = int(os.environ.get("REDIS_PORT", 6379))
        redis_password = os.environ.get("REDIS_PASSWORD", None)
        self.redis_client = redis.Redis(
            host=redis_host,
            port=redis_port,
            password=redis_password,
            decode_responses=True
        )
        self.token_limit = 5000
        self.max_messages = 20  # 最大保存的消息数量
        self.encoding = tiktoken.get_encoding("cl100k_base")  # OpenAI通用编码
        self.db = db

    def create_session(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        """创建新的会话
        
        Args:
            user_id: 用户ID（可选）
            
        Returns:
            包含会话信息的字典
        """
        session_id = str(uuid.uuid4())
        timestamp = int(time.time())
        
        session_data = {
            "session_id": session_id,
            "created_at": str(timestamp),
            "updated_at": str(timestamp),
            "message_count": "0"
        }
        
        if user_id:
            session_data["user_id"] = user_id
        
        # 存储会话信息到Redis
        self.redis_client.hset(f"session:{session_id}", mapping=session_data)
        
        # 如果有DB连接，同步存储到数据库
        if self.db:
            try:
                chat_session = ChatSession(
                    id=uuid.UUID(session_id),
                    user_id=uuid.UUID(user_id) if user_id else None,
                    title="新对话"
                )
                self.db.add(chat_session)
                self.db.commit()
                self.db.refresh(chat_session)
            except Exception as e:
                print(f"Error creating session in DB: {e}")
                self.db.rollback()

        return session_data
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取会话信息
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话信息，如果不存在则返回None
        """
        session_data = self.redis_client.hgetall(f"session:{session_id}")
        if session_data:
            return session_data

        # 如果Redis中没有，且有DB连接，尝试从数据库恢复
        if self.db:
            return self._restore_session_from_db(session_id)
            
        return None

    def _restore_session_from_db(self, session_id: str) -> Optional[Dict[str, Any]]:
        """从数据库恢复会话到Redis"""
        try:
            # 查询会话
            session = self.db.query(ChatSession).filter(ChatSession.id == uuid.UUID(session_id)).first()
            if not session:
                return None
            # 重建会话数据
            timestamp = int(session.updated_at.timestamp())
            session_data = {
                "session_id": str(session.id),
                "created_at": str(int(session.created_at.timestamp())),
                "updated_at": str(timestamp),
                "user_id": str(session.user_id) if session.user_id else "",
                "message_count": "0" # 将在恢复消息时更新
            }
            
            # 查询消息（获取最近的max_messages条）
            messages = self.db.query(ChatMessage).filter(
                ChatMessage.session_id == uuid.UUID(session_id)
            ).order_by(ChatMessage.created_at.desc()).limit(self.max_messages).all()
            
            # 按时间正序排列
            messages.reverse()
            
            pipeline = self.redis_client.pipeline()
            
            # 存储消息
            for msg in messages:
                msg_timestamp = int(msg.created_at.timestamp())
                msg_id = str(msg.id)
                msg_data = {
                    "message_id": msg_id,
                    "session_id": str(session.id),
                    "role": msg.role,
                    "content": msg.content,
                    "created_at": str(msg_timestamp)
                }
                
                # 存储消息详情
                pipeline.hset(f"message:{session_id}:{msg_id}", mapping=msg_data)
                # 添加到有序集合
                pipeline.zadd(f"session:{session_id}:messages", {msg_id: msg_timestamp})
            
            # 更新会话元数据
            session_data["message_count"] = str(len(messages))
            # 移除空值字段
            session_data = {k: v for k, v in session_data.items() if v is not None}
            
            pipeline.hset(f"session:{session_id}", mapping=session_data)
            pipeline.execute()
            
            return session_data
            
        except Exception as e:
            print(f"Error restoring session from DB: {e}")
            return None
    
    def add_message(self, session_id: str, role: str, content: str, 
                   thinking: Optional[str] = None, 
                   references_data: Optional[Dict[str, Any]] = None,
                   image_results: Optional[List[Dict[str, Any]]] = None) -> bool:
        """向会话添加消息
        
        Args:
            session_id: 会话ID
            role: 消息角色（user或assistant）
            content: 消息内容
            thinking: 思考过程
            references_data: 引用数据
            image_results: 图片结果
            
        Returns:
            是否成功添加
        """
        # 检查会话是否存在
        session = self.get_session(session_id)
        if not session:
            return False
        
        message_id = str(uuid.uuid4())
        timestamp = int(time.time())
        
        message_data = {
            "message_id": message_id,
            "session_id": session_id,
            "role": role,
            "content": content,
            "created_at": str(timestamp)
        }
        
        if thinking:
            message_data["thinking"] = thinking
            
        if references_data:
            message_data["references_data"] = json.dumps(references_data, ensure_ascii=False)
            
        if image_results:
            message_data["image_results"] = json.dumps(image_results, ensure_ascii=False)
        
        try:
            # 使用 pipeline 保证原子性
            pipeline = self.redis_client.pipeline()
            
            # 存储消息到Redis
            message_key = f"message:{session_id}:{message_id}"
            pipeline.hset(message_key, mapping=message_data)
            
            # 添加到会话的消息列表（按时间排序）
            pipeline.zadd(f"session:{session_id}:messages", {message_id: timestamp})
            
            # 更新会话信息
            message_count = int(session.get("message_count", "0")) + 1
            pipeline.hset(f"session:{session_id}", "message_count", str(message_count))
            pipeline.hset(f"session:{session_id}", "updated_at", str(timestamp))
            
            # 如果消息数量超过限制，删除最早的消息
            if message_count > self.max_messages:
                oldest_message_ids = self.redis_client.zrange(f"session:{session_id}:messages", 0, 0)
                if oldest_message_ids:
                    oldest_id = oldest_message_ids[0]
                    # 删除消息
                    pipeline.delete(f"message:{session_id}:{oldest_id}")
                    # 从会话消息列表中移除
                    pipeline.zrem(f"session:{session_id}:messages", oldest_id)
                    # 更新计数
                    pipeline.hincrby(f"session:{session_id}", "message_count", -1)
            
            pipeline.execute()
            
            # 如果有DB连接，同步存储到数据库
            if self.db:
                try:
                    chat_message = ChatMessage(
                        id=uuid.UUID(message_id),
                        session_id=uuid.UUID(session_id),
                        role=role,
                        content=content,
                        thinking=thinking,
                        references_data=references_data,
                        image_results=image_results,
                        created_at=datetime.fromtimestamp(timestamp)
                    )
                    self.db.add(chat_message)
                    
                    # 同时更新会话的updated_at
                    chat_session = self.db.query(ChatSession).filter(ChatSession.id == uuid.UUID(session_id)).first()
                    if chat_session:
                        chat_session.updated_at = datetime.fromtimestamp(timestamp)
                        
                        # 如果是第一条用户消息，自动生成标题
                        if role == "user" and (chat_session.title == "新对话" or not chat_session.title):
                             chat_session.title = content[:20] + ("..." if len(content) > 20 else "")
                    
                    self.db.commit()
                except Exception as e:
                    print(f"Error saving message to DB: {e}")
                    self.db.rollback()

            return True
        except Exception as e:
            print(f"Error adding message to redis: {str(e)}")
            return False
    
    def get_history(self, session_id: str) -> List[Dict[str, Any]]:
        """获取会话历史消息
        
        Args:
            session_id: 会话ID
            
        Returns:
            历史消息列表
        """
        # 确保会话已加载（如果Redis中失效，尝试从DB恢复）
        self.get_session(session_id)

        # 获取会话的所有消息ID（按时间排序）
        message_ids = self.redis_client.zrange(f"session:{session_id}:messages", 0, -1)
        
        # 获取所有消息
        messages = []
        for msg_id in message_ids:
            msg_data = self.redis_client.hgetall(f"message:{session_id}:{msg_id}")
            if msg_data:
                messages.append(msg_data)
        
        return messages
    
    def get_messages_for_prompt(self, session_id: str) -> List[Dict[str, str]]:
        """获取格式化的历史消息，适用于提示词
        
        Args:
            session_id: 会话ID
            
        Returns:
            格式化的消息列表，优先保留最近的消息
        """
        history = self.get_history(session_id)
        formatted_messages = []
        total_tokens = 0
        
        # 从最近的消息开始处理（倒序）
        history.reverse()
        
        for msg in history:
            # 过滤出需要的字段
            formatted_msg = {
                "role": msg["role"],
                "content": msg["content"]
            }
            
            # 计算tokens
            msg_tokens = len(self.encoding.encode(msg["content"]))
            
            # 如果添加此消息会超出token限制，则跳出循环
            if total_tokens + msg_tokens > self.token_limit:
                break
                
            # 添加消息并累计tokens（添加到列表前面，保持时间顺序）
            formatted_messages.insert(0, formatted_msg)
            total_tokens += msg_tokens
        
        # 此时消息已经按时间顺序排列（最早的在前面），无需再次反转
        return formatted_messages 