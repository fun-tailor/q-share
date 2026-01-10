"""
路径处理模块
支持开发环境和打包环境的路径统一
"""
import os
import sys
from pathlib import Path

def get_base_path() -> str:
    """
    获取应用基础路径
    
    在开发环境: 返回项目根目录
    在打包环境: 返回exe文件所在目录
    """
    if getattr(sys, 'frozen', False):
        # 打包后的环境: exe所在目录
        return os.path.dirname(sys.executable)
    else:
        # 开发环境: 项目根目录（main.py所在目录的父目录）
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_templates_path() -> str:
    """获取模板目录路径"""
    base_path = get_base_path()
    templates_path = os.path.join(base_path, "templates")
    
    # 确保目录存在
    Path(templates_path).mkdir(parents=True, exist_ok=True)
    return templates_path


def get_static_path() -> str:
    """获取静态资源目录路径"""
    base_path = get_base_path()
    static_path = os.path.join(base_path, "static")
    
    # 确保目录存在
    Path(static_path).mkdir(parents=True, exist_ok=True)
    return static_path


def get_uploads_path() -> str:
    """获取上传文件目录路径"""
    base_path = get_base_path()
    uploads_path = os.path.join(base_path, "uploads")
    
    # 确保目录存在
    Path(uploads_path).mkdir(parents=True, exist_ok=True)
    return uploads_path


def get_db_path() -> str:
    """获取数据库文件路径"""
    base_path = get_base_path()
    return os.path.join(base_path, "files.db")


def get_log_path() -> str:
    """获取日志文件路径"""
    base_path = get_base_path()
    log_dir = os.path.join(base_path, "logs")
    
    # 确保日志目录存在
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    return os.path.join(log_dir, "fastapi_app.log")


# def get_config_path() -> str:
#     """获取配置文件路径"""
#     base_path = get_base_path()
#     return os.path.join(base_path, "config.ini")


def ensure_directories():
    """确保所有必要的目录都存在"""
    directories = [
        get_templates_path(),
        get_static_path(),
        get_uploads_path(),
        os.path.join(get_base_path(), "logs"),
        os.path.join(get_base_path(), "static", "css"),
        os.path.join(get_base_path(), "static", "js"),
        os.path.join(get_base_path(), "static", "img"),
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"确保目录存在: {directory}")


# 导出路径变量，便于其他模块使用
BASE_PATH = get_base_path()
TEMPLATES_PATH = get_templates_path()
STATIC_PATH = get_static_path()
UPLOADS_PATH = get_uploads_path()
DB_PATH = get_db_path()
LOG_PATH = get_log_path()