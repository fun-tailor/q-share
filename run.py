##!/usr/bin/env python3
"""
FastAPI 快传 启动脚本
"""
import uvicorn
import os
import sys

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    # 确保在正确的目录下运行
    current_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(current_dir)
    
    print("快传 FastAPI 版本启动中...")
    print("API文档: http://localhost:5000/docs (# 受cds网络影响)")
    print("OpenAPI 规范文件：http://localhost:5000/openapi.json")
    print("重定向文档: http://localhost:5000/redoc")
    print("首页: http://localhost:5000/")
    # print("管理后台: http://localhost:5000/admin")
    print("=" * 50)
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=5000,
        reload=True,  # 开发环境使用，生产环境应设为False
        log_level="info"
    )