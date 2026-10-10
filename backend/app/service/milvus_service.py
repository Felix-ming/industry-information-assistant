# Copyright © 2026 深圳市深维智见教育科技有限公司 版权所有
# 未经授权，禁止转售或仿制。

"""Milvus 向量存储服务"""
import os
from typing import List, Dict, Any, Optional
from pymilvus import (
    connections,
    Collection,
    CollectionSchema,
    FieldSchema,
    DataType,
    utility,
    AnnSearchRequest,
    RRFRanker,
)


class MilvusService:
    """Milvus 向量存储服务"""

    def __init__(self):
        self.host = os.getenv("MILVUS_HOST", "localhost")
        self.port = int(os.getenv("MILVUS_PORT", "19530"))
        self.vector_dim = 1024  # text-embedding-v4 维度
        self._connect()

    def _connect(self):
        """连接到 Milvus"""
        try:
            connections.connect(
                alias="default",
                host=self.host,
                port=self.port,
            )
            print(f"已连接到 Milvus: {self.host}:{self.port}")
        except Exception as e:
            print(f"连接 Milvus 失败: {e}")
            raise

    def create_collection(self, collection_name: str) -> Collection:
        """
        创建集合（如果不存在）

        Args:
            collection_name: 集合名称

        Returns:
            Collection 对象
        """
        # 检查集合是否存在
        if utility.has_collection(collection_name):
            print(f"集合 {collection_name} 已存在")
            collection = Collection(collection_name)
            collection.load()
            return collection

        # 定义字段
        fields = [
            FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=64),
            FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=64),
            FieldSchema(name="kb_id", dtype=DataType.VARCHAR, max_length=128),
            FieldSchema(name="filename", dtype=DataType.VARCHAR, max_length=512),
            FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=65535),
            FieldSchema(name="chunk_index", dtype=DataType.INT64),
            FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=self.vector_dim),
            # 新增稀疏向量字段
            FieldSchema(name="sparse_vector", dtype=DataType.SPARSE_FLOAT_VECTOR),
        ]

        schema = CollectionSchema(fields=fields, description=f"Knowledge base: {collection_name}")
        collection = Collection(name=collection_name, schema=schema)

        # 创建索引
        # 稠密向量索引
        dense_index_params = {
            "metric_type": "COSINE",
            "index_type": "IVF_FLAT",
            "params": {"nlist": 128},
        }
        collection.create_index(field_name="vector", index_params=dense_index_params)
        
        # 稀疏向量索引
        sparse_index_params = {
            "metric_type": "IP",
            "index_type": "SPARSE_INVERTED_INDEX",
            "params": {"drop_ratio_build": 0.2},
        }
        collection.create_index(field_name="sparse_vector", index_params=sparse_index_params)

        # 加载集合到内存
        collection.load()

        print(f"集合 {collection_name} 创建成功 (Hybrid Schema)")
        return collection

    def insert_documents(
        self,
        collection_name: str,
        documents: List[Dict[str, Any]],
    ) -> int:
        """
        插入文档
        
        Args:
            collection_name: 集合名称
            documents: 文档列表
        
        Returns:
            插入的文档数量
        """
        collection = self.create_collection(collection_name)

        # 准备数据
        ids = [doc["id"] for doc in documents]
        doc_ids = [doc["doc_id"] for doc in documents]
        kb_ids = [doc["kb_id"] for doc in documents]
        filenames = [doc["filename"] for doc in documents]
        contents = [doc["content"][:65535] for doc in documents]
        chunk_indices = [doc["chunk_index"] for doc in documents]
        vectors = [doc["vector"] for doc in documents]
        # 获取稀疏向量，如果没有则提供空字典
        sparse_vectors = [doc.get("sparse_vector", {}) for doc in documents]

        # 插入数据
        data = [ids, doc_ids, kb_ids, filenames, contents, chunk_indices, vectors, sparse_vectors]
        collection.insert(data)
        collection.flush()

        print(f"成功插入 {len(documents)} 条文档到 {collection_name}")
        return len(documents)

    def search(
        self,
        collection_name: str,
        query_vector: List[float],
        top_k: int = 5,
        kb_id: Optional[str] = None,
        query_sparse_vector: Optional[Dict[int, float]] = None,
    ) -> List[Dict[str, Any]]:
        """
        向量搜索 (支持混合检索)
        
        Args:
            collection_name: 集合名称
            query_vector: 稠密查询向量
            top_k: 返回结果数量
            kb_id: 知识库ID（可选，用于过滤）
            query_sparse_vector: 稀疏查询向量（可选，提供则进行混合检索）
        
        Returns:
            搜索结果列表
        """
        if not utility.has_collection(collection_name):
            print(f"集合 {collection_name} 不存在")
            return []

        collection = Collection(collection_name)
        collection.load()

        # 构建过滤表达式
        expr = f'kb_id == "{kb_id}"' if kb_id else ""

        # 输出字段
        output_fields = ["id", "doc_id", "kb_id", "filename", "content", "chunk_index"]

        # 如果没有稀疏向量，执行普通稠密向量搜索
        if not query_sparse_vector:
            search_params = {
                "metric_type": "COSINE",
                "params": {"nprobe": 10},
            }
            results = collection.search(
                data=[query_vector],
                anns_field="vector",
                param=search_params,
                limit=top_k,
                expr=expr if expr else None,
                output_fields=output_fields,
            )
        else:
            # 混合检索 (Hybrid Search)
            # 1. 稠密向量搜索请求
            dense_search_params = {"metric_type": "COSINE", "params": {"nprobe": 10}}
            dense_req = AnnSearchRequest(
                data=[query_vector],
                anns_field="vector",
                param=dense_search_params,
                limit=top_k,
                expr=expr if expr else None,
            )
            
            # 2. 稀疏向量搜索请求
            sparse_search_params = {"metric_type": "IP", "params": {"drop_ratio_search": 0.2}}
            sparse_req = AnnSearchRequest(
                data=[query_sparse_vector],
                anns_field="sparse_vector",
                param=sparse_search_params,
                limit=top_k,
                expr=expr if expr else None,
            )
            
            # 3. 执行混合检索 (使用 RRF 重排序)
            # RRF 参数 k 默认 60
            rerank = RRFRanker(k=60)
            results = collection.hybrid_search(
                reqs=[dense_req, sparse_req],
                rerank=rerank,
                limit=top_k,
                output_fields=output_fields,
            )

        # 格式化结果
        formatted_results = []
        for hits in results:
            for hit in hits:
                formatted_results.append({
                    "id": hit.entity.get("id"),
                    "doc_id": hit.entity.get("doc_id"),
                    "kb_id": hit.entity.get("kb_id"),
                    "filename": hit.entity.get("filename"),
                    "content": hit.entity.get("content"),
                    "chunk_index": hit.entity.get("chunk_index"),
                    "score": hit.score,
                })

        return formatted_results

    def delete_by_doc_id(self, collection_name: str, doc_id: str) -> bool:
        """
        根据文档ID删除所有相关切片

        Args:
            collection_name: 集合名称
            doc_id: 文档ID

        Returns:
            是否成功
        """
        if not utility.has_collection(collection_name):
            return True

        try:
            collection = Collection(collection_name)
            expr = f'doc_id == "{doc_id}"'
            collection.delete(expr)
            print(f"已删除文档 {doc_id} 的所有切片")
            return True
        except Exception as e:
            print(f"删除文档失败: {e}")
            return False

    def delete_collection(self, collection_name: str) -> bool:
        """
        删除集合

        Args:
            collection_name: 集合名称

        Returns:
            是否成功
        """
        try:
            if utility.has_collection(collection_name):
                utility.drop_collection(collection_name)
                print(f"集合 {collection_name} 已删除")
            return True
        except Exception as e:
            print(f"删除集合失败: {e}")
            return False

    def get_collection_stats(self, collection_name: str) -> Dict[str, Any]:
        """
        获取集合统计信息

        Args:
            collection_name: 集合名称

        Returns:
            统计信息
        """
        if not utility.has_collection(collection_name):
            return {"exists": False}

        collection = Collection(collection_name)
        return {
            "exists": True,
            "name": collection_name,
            "num_entities": collection.num_entities,
        }

    def get_chunks_by_filename(
        self,
        collection_name: str,
        filename: str,
        limit: int = 1000,
    ) -> List[Dict[str, Any]]:
        """
        根据文件名获取所有切片

        Args:
            collection_name: 集合名称
            filename: 文件名
            limit: 最大返回数量

        Returns:
            切片列表
        """
        if not utility.has_collection(collection_name):
            print(f"集合 {collection_name} 不存在")
            return []

        try:
            collection = Collection(collection_name)
            collection.load()

            # 查询表达式
            expr = f'filename == "{filename}"'

            results = collection.query(
                expr=expr,
                output_fields=["id", "doc_id", "kb_id", "filename", "content", "chunk_index"],
                limit=limit,
            )

            # 按 chunk_index 排序
            results.sort(key=lambda x: x.get("chunk_index", 0))

            return results
        except Exception as e:
            print(f"查询切片失败: {e}")
            return []


# 单例实例
_milvus_service: Optional[MilvusService] = None


def get_milvus_service() -> MilvusService:
    """获取 Milvus 服务单例"""
    global _milvus_service
    if _milvus_service is None:
        _milvus_service = MilvusService()
    return _milvus_service
