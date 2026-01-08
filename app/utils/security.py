import secrets
import os
from typing import List

# 安全相关的工具函数


def generate_secure_filename(filename: str) -> str:
    """生成安全的文件名"""
    # 获取文件扩展名
    if '.' in filename:
        ext = filename.rsplit('.', 1)[1].lower()
        # 生成安全的文件名部分
        secure_name = secrets.token_urlsafe(16)
        return f"{secure_name}.{ext}"
    else:
        return secrets.token_urlsafe(16)


def validate_file_extension(filename: str, allowed_extensions: List[str]) -> bool:
    """验证文件扩展名"""
    if not filename or '.' not in filename:
        return False
    
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in allowed_extensions


def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} TB"


def sanitize_html(text: str) -> str:
    """简单的HTML转义"""
    if not text:
        return ""
    
    replacements = {
        '&': '&',
        '<': '<',
        '>': '>',
        '"': '"',
        "'": "'"
    }
    
    for char, replacement in replacements.items():
        text = text.replace(char, replacement)
    
    return text


def is_safe_path(path: str, base_dir: str = None) -> bool:
    """检查路径是否安全，防止路径遍历攻击"""
    if base_dir is None:
        return True
    
    # 将路径标准化
    abs_path = os.path.abspath(path)
    abs_base = os.path.abspath(base_dir)
    
    # 检查是否在基础目录内
    return abs_path.startswith(abs_base)