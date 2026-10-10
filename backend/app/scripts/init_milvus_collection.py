import os
import sys

# 确保能找到 app 模块
sys.path.append(os.getcwd())

from app.service.milvus_service import MilvusService
from app.config.llm_config import get_config

def init_milvus():
    print("========== 开始初始化 Milvus 向量集合 ==========")
    
    # 获取配置
    config = get_config()
    collection_name = "knowledge_base"  # 这是硬编码在 DeepScout 里的名字
    dim = 1536  # 假设使用的是 OpenAI Embedding (text-embedding-3-small)
    
    # 初始化服务
    service = MilvusService()
    
    # 引入 pymilvus 的 utility
    from pymilvus import utility
    
    # 检查集合是否存在
    if utility.has_collection(collection_name):
        print(f"集合 '{collection_name}' 已存在，准备重建...")
        utility.drop_collection(collection_name)
    
    # 创建集合
    print(f"正在创建集合: {collection_name}, 维度: {dim}")
    # 注意：这里需要调用 MilvusService 内部的方法来创建
    # 假设 service.create_collection 是我们要找的方法
    # 如果 service 没有暴露这个方法，我们需要看源码
    
    try:
        # 修改：create_collection 只接受一个参数，维度由 Service 内部决定
        service.create_collection(collection_name)
        print(f"✅ 集合 '{collection_name}' 创建成功！")
    except Exception as e:
        print(f"❌ 创建集合失败: {e}")
        # 尝试打印更多调试信息
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    init_milvus()
