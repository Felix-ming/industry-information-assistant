import requests
import os

# 配置
# 确保使用绝对路径，并处理 Windows 路径中的反斜杠
FILE_PATH = r"c:\Users\zhonghaoming\Desktop\workspace\industry_information_assistant\data\华鑫证券.pdf"
URL = "http://localhost:8000/documents/upload"
PARAMS = {"index_name": "knowledge_base"}

def main():
    # 检查文件
    if not os.path.exists(FILE_PATH):
        print(f"❌ 文件不存在: {FILE_PATH}")
        return

    # 上传
    print(f"========== 开始上传文件 ==========")
    print(f"文件路径: {FILE_PATH}")
    print(f"目标集合: {PARAMS['index_name']}")
    
    try:
        with open(FILE_PATH, "rb") as f:
            files = {"file": f}
            response = requests.post(URL, params=PARAMS, files=files)
            
            if response.status_code == 200:
                print("✅ 上传成功！")
                try:
                    print("响应数据:", response.json())
                except:
                    print("响应文本:", response.text)
            else:
                print(f"❌ 上传失败 (Status: {response.status_code})")
                print("响应内容:", response.text)
                
    except Exception as e:
        print(f"❌ 请求发生异常: {e}")
        print("请检查后端服务是否已启动 (http://localhost:8000)")

if __name__ == "__main__":
    main()
