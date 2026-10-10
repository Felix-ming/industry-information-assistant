# Copyright © 2026 深圳市深维智见教育科技有限公司 版权所有
# 未经授权，禁止转售或仿制。

"""DocMind 文档智能解析服务"""
import os
import time
import hashlib
from typing import List, Dict, Any, Optional
from alibabacloud_docmind_api20220711.client import Client as DocMindClient
from alibabacloud_docmind_api20220711 import models as docmind_models
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_tea_util import models as util_models

from service.embedding_service import generate_embedding, generate_sparse_embedding
from service.milvus_service import get_milvus_service


class DocMindService:
    """DocMind 文档解析服务"""

    def __init__(self):
        # 尝试读取两种常见的环境变量名
        self.access_key_id = os.getenv("DOCMIND_ACCESS_KEY_ID") or os.getenv("ALIYUN_ACCESS_KEY_ID")
        self.access_key_secret = os.getenv("DOCMIND_ACCESS_KEY_SECRET") or os.getenv("ALIYUN_ACCESS_KEY_SECRET")
        
        print(f"[DocMind] 初始化检查: AK={'存在' if self.access_key_id else '缺失'}, SK={'存在' if self.access_key_secret else '缺失'}")
        
        if not self.access_key_id or not self.access_key_secret:
            print("[DocMind] 警告: 未配置 DocMind 密钥，文档解析功能将不可用！")
            
        self.endpoint = "docmind-api.cn-hangzhou.aliyuncs.com"
        self.client = self._create_client()

    def _create_client(self) -> DocMindClient:
        """创建 DocMind 客户端"""
        config = open_api_models.Config(
            access_key_id=self.access_key_id,
            access_key_secret=self.access_key_secret,
        )
        config.endpoint = self.endpoint
        return DocMindClient(config)

    def submit_job(self, file_path: str, file_name: str) -> Optional[str]:
        """
        提交文档解析任务

        Args:
            file_path: 文件路径
            file_name: 文件名

        Returns:
            任务 ID，失败返回 None
        """
        try:
            request = docmind_models.SubmitDocParserJobAdvanceRequest(
                file_url_object=open(file_path, "rb"),
                file_name=file_name,
                file_name_extension=file_name.split('.')[-1] if '.' in file_name else None,
            )

            runtime = util_models.RuntimeOptions()
            response = self.client.submit_doc_parser_job_advance(request, runtime)

            if response.body and response.body.data:
                task_id = response.body.data.id
                print(f"任务已提交，任务ID: {task_id}")
                return task_id
            return None

        except Exception as e:
            print(f"❌ 提交任务失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def query_status(self, task_id: str) -> Optional[Dict]:
        """
        查询任务状态

        Args:
            task_id: 任务ID

        Returns:
            任务状态信息
        """
        try:
            request = docmind_models.QueryDocParserStatusRequest(id=task_id)
            response = self.client.query_doc_parser_status(request)
            if response.body and response.body.data:
                return response.body.data.to_map()
            return None
        except Exception as e:
            print(f"查询状态失败: {e}")
            return None

    def wait_for_completion(self, task_id: str, poll_interval: int = 5, max_wait: int = 300) -> bool:
        """
        等待任务完成

        Args:
            task_id: 任务ID
            poll_interval: 轮询间隔（秒）
            max_wait: 最大等待时间（秒）

        Returns:
            任务是否成功完成
        """
        print("开始轮询任务状态...")
        start_time = time.time()

        while time.time() - start_time < max_wait:
            status_data = self.query_status(task_id)
            if not status_data:
                print("查询状态失败")
                return False

            status = status_data.get('Status', '').lower()
            print(f"当前状态: {status}")

            if status == 'success':
                print("任务已成功完成")
                return True
            elif status == 'failed':
                print("任务执行失败")
                return False
            else:
                # 任务仍在处理中
                time.sleep(poll_interval)

        print("等待超时")
        return False

    def get_result(self, task_id: str, layout_num: int = 0, layout_step_size: int = 10) -> Optional[Any]:
        """
        获取文档解析结果（支持增量获取）

        Args:
            task_id: 任务ID
            layout_num: 起始布局编号
            layout_step_size: 步长

        Returns:
            解析结果
        """
        try:
            request = docmind_models.GetDocParserResultRequest(
                id=task_id,
                layout_step_size=layout_step_size,
                layout_num=layout_num
            )
            response = self.client.get_doc_parser_result(request)
            return response.body.data if response.body.data else None
        except Exception as e:
            print(f"获取结果失败: {e}")
            return None

    def collect_all_results(self, task_id: str, layout_step_size: int = 10) -> str:
        """
        收集所有解析结果

        Args:
            task_id: 任务ID
            layout_step_size: 步长

        Returns:
            完整的文本内容
        """
        all_text = ""
        layout_num = 0

        while True:
            result_data = self.get_result(task_id, layout_num, layout_step_size)
            if not result_data:
                break

            # 尝试获取 layouts
            layouts = None
            if hasattr(result_data, 'layouts'):
                layouts = result_data.layouts
            elif isinstance(result_data, dict):
                layouts = result_data.get('layouts', [])

            if not layouts:
                break

            print(f"获取到 {len(layouts)} 个布局块 (从 {layout_num} 开始)")

            # 提取文本
            for layout in layouts:
                # 优先使用 markdownContent
                if hasattr(layout, 'markdown_content') and layout.markdown_content:
                    all_text += layout.markdown_content + "\n"
                elif hasattr(layout, 'markdownContent') and layout.markdownContent:
                    all_text += layout.markdownContent + "\n"
                elif isinstance(layout, dict):
                    if layout.get('markdownContent'):
                        all_text += layout['markdownContent'] + "\n"
                    elif layout.get('text'):
                        all_text += layout['text'] + "\n"
                # 尝试 text 属性
                elif hasattr(layout, 'text') and layout.text:
                    all_text += layout.text + "\n"

            # 更新下次获取的起始位置
            layout_num += len(layouts)

            # 如果获取到的数量小于步长，说明已经获取完所有内容
            if len(layouts) < layout_step_size:
                break

        return all_text


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """
    使用 LangChain 的 RecursiveCharacterTextSplitter 进行企业级文本切分
    策略：
    1. 优先使用双换行符（段落）切分
    2. 其次使用单换行符（句子）切分
    3. 再次使用句号等标点符号切分
    4. 最后强制按字符切分
    
    这种递归策略能最大程度保留语义完整性，避免将一个完整的句子或段落强行切断。
    """
    if not text:
        return []

    try:
        from langchain.text_splitter import RecursiveCharacterTextSplitter
        
        # 定义分隔符列表，按优先级排序
        separators = ["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""]
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=overlap,
            length_function=len,
            separators=separators,
            is_separator_regex=False
        )
        
        chunks = text_splitter.split_text(text)
        return chunks
        
    except ImportError:
        print("Warning: langchain not installed, falling back to simple chunking")
        # 降级方案：简单的递归切分实现（不依赖 LangChain）
        return _simple_recursive_chunk(text, chunk_size, overlap)

def _simple_recursive_chunk(text: str, chunk_size: int, overlap: int) -> List[str]:
    """简单的递归切分实现（无外部依赖版）"""
    if not text:
        return []
        
    if len(text) <= chunk_size:
        return [text]
        
    # 尝试寻找最佳分割点  
    separators = ["\n\n", "\n", "。", "！", "？", ".", "!", "?", " "]
    
    for sep in separators:
        # 在前半部分寻找分割点（为了保持 chunk_size 限制）
        # 但为了尽可能填满 chunk，我们从 chunk_size 附近往前找
        limit = min(len(text), chunk_size)
        split_point = text.rfind(sep, 0, limit)
        
        if split_point != -1:
            # 找到了分割点
            # 如果分割点太靠前（比如第一个字就是），且不是唯一的分割符，则忽略，继续找下一个
            if split_point < limit * 0.2 and len(text) > chunk_size:
                continue
                
            # 切分
            chunk = text[:split_point + len(sep)]
            remaining = text[split_point + len(sep) - overlap:] # 保留 overlap
            
            # 递归处理剩余部分
            return [chunk] + _simple_recursive_chunk(remaining, chunk_size, overlap)
            
    # 如果找不到任何分割符，强制切分
    chunk = text[:chunk_size]
    remaining = text[chunk_size - overlap:]
    return [chunk] + _simple_recursive_chunk(remaining, chunk_size, overlap)


def process_document_with_docmind(
    file_path: str,
    file_name: str,
    index_name: str,
    chunk_size: int = 500
) -> Dict[str, Any]:
    """
    使用 DocMind 处理文档

    Args:
        file_path: 文件路径
        file_name: 文件名
        index_name: ES 索引名
        chunk_size: 切片大小

    Returns:
        处理结果
    """
    result = {
        "success": False,
        "message": "",
        "document_count": 0,
    }

    try:
        print(f"开始处理文档: {file_name}")

        # 1. 初始化服务并提交任务
        service = DocMindService()
        task_id = service.submit_job(file_path, file_name)

        if not task_id:
            result["message"] = "文档提交失败"
            print(result["message"])
            return result

        # 2. 等待任务完成
        if not service.wait_for_completion(task_id):
            result["message"] = "文档解析任务失败或超时"
            print(result["message"])
            return result

        # 3. 收集解析结果
        print("开始收集解析结果...")
        text = service.collect_all_results(task_id)

        if not text or not text.strip():
            result["message"] = "文档内容为空"
            print(result["message"])
            return result

        print(f"解析到文本长度: {len(text)}")

        # 4. 文本切分
        chunks = chunk_text(text, chunk_size=chunk_size)

        if not chunks:
            result["message"] = "文档切分失败"
            print(result["message"])
            return result

        print(f"文档切分完成，共 {len(chunks)} 个切片")

        # 5. 生成向量嵌入
        print("开始生成向量嵌入...")
        embeddings = generate_embedding(chunks)

        if not embeddings:
            result["message"] = "向量生成失败: 返回为空"
            print(result["message"])
            return result

        if len(embeddings) != len(chunks):
            result["message"] = f"向量生成失败: 数量不匹配 ({len(embeddings)} vs {len(chunks)})"
            print(result["message"])
            return result

        print(f"向量生成完成，维度: {len(embeddings[0])}")

        # 6. 构建 Milvus 文档
        doc_id = hashlib.md5(file_name.encode()).hexdigest()
        documents = []

        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            chunk_id = hashlib.md5(f"{file_name}_{i}_{chunk[:50]}".encode()).hexdigest()
            
            # 生成稀疏向量
            sparse_vector = generate_sparse_embedding(chunk)

            doc = {
                "id": chunk_id,
                "doc_id": doc_id,
                "kb_id": index_name,
                "filename": file_name,
                "content": chunk,
                "chunk_index": i,
                "vector": embedding,
                "sparse_vector": sparse_vector,
            }
            documents.append(doc)

        # 7. 插入 Milvus
        print(f"开始插入 Milvus，集合: {index_name}")
        milvus = get_milvus_service()
        milvus.insert_documents(index_name, documents)

        result["success"] = True
        result["message"] = f"成功处理 {len(documents)} 个切片"
        result["document_count"] = len(documents)

        print(f"文档处理完成: {result['message']}")

    except Exception as e:
        result["message"] = f"处理失败: {str(e)}"
        print(f"文档处理异常: {e}")
        import traceback
        traceback.print_exc()

    return result
