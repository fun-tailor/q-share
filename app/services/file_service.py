import os
import uuid
import secrets
from datetime import datetime, timedelta
from typing import Tuple, Optional
from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException, status

from ..models import File
from ..config import get_config


def generate_codes(db: Session) -> Tuple[str, str]:
    """生成提取码和删除码"""
    while True:
        extract_code = secrets.token_urlsafe(4)[:6].upper()
        if not db.query(File).filter(File.extract_code == extract_code).first():
            break
            
    while True:
        delete_code = secrets.token_urlsafe(12)
        if not db.query(File).filter(File.delete_code == delete_code).first():
            break
            
    return extract_code, delete_code


async def validate_upload_file(file: UploadFile, db: Session) -> tuple:
    """验证上传文件"""
    # 从数据库获取配置的限制
    max_upload_size = int(get_config('max_upload_size', '50', db)) * 1024 * 1024
    allowed_extensions = get_config('allowed_extensions', '', db).split(',')
    
    # 检查文件名
    if not file.filename or '.' not in file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件名无效"
        )
    
    # 检查文件扩展名
    file_extension = file.filename.rsplit('.', 1)[1].lower()
    if allowed_extensions and file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'不支持的文件类型：{file_extension}，支持的类型：{", ".join(allowed_extensions)}'
        )
    
    # 读取文件内容并检查大小
    file_content = await file.read()
    if len(file_content) > max_upload_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'文件大小超过限制（{max_upload_size // (1024*1024)}MB）'
        )
    
    # 重置文件指针
    await file.seek(0)
    
    return file_content, file_extension


async def save_uploaded_file(
    file: UploadFile,
    max_downloads: int,
    expire_hours: int,
    db: Session,
    note: Optional[str] = None,
    share_to_square: bool = False,
    extract_code: Optional[str] = None
) -> dict:
    """保存上传文件并创建数据库记录"""
    # 验证文件
    file_content, file_extension = await validate_upload_file(file, db)
    
    # 生成代码（如果提供了预生成的取件码，则使用它）
    if extract_code:
        # 验证预生成的取件码是否已存在
        existing_file = db.query(File).filter(File.extract_code == extract_code).first()
        if existing_file:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="取件码已被使用"
            )
        delete_code = secrets.token_urlsafe(12)
    else:
        extract_code, delete_code = generate_codes(db)
    
    # 生成文件ID和路径
    file_id = uuid.uuid4().hex
    filename_on_disk = f"{file_id}"
    upload_folder = get_config('upload_folder', 'uploads', db)
    save_path = os.path.join(upload_folder, filename_on_disk)
    
    # 确保上传目录存在
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    
    # 保存文件
    try:
        # 由于我们已经读取了文件内容，需要重新定位指针
        await file.seek(0)
        content = await file.read()
        with open(save_path, 'wb') as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件保存失败: {str(e)}"
        )
    
    # 获取文件大小
    file_size = os.path.getsize(save_path)
    
    # 创建数据库记录
    try:
        new_file = File(
            original_filename=file.filename,
            filename_on_disk=filename_on_disk,
            extract_code=extract_code,
            delete_code=delete_code,
            expires_at=datetime.now() + timedelta(hours=expire_hours),
            max_downloads=max_downloads,
            note=note,
            share_to_square=share_to_square,
            file_size=file_size
        )
        
        db.add(new_file)
        db.commit()
        db.refresh(new_file)
        
        return {
            'extract_code': extract_code,
            'delete_code': delete_code,
            'filename': file.filename
        }
    except Exception as e:
        # 如果数据库操作失败，删除已保存的文件
        if os.path.exists(save_path):
            os.remove(save_path)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"数据库操作失败: {str(e)}"
        )


def get_file_by_extract_code(extract_code: str, db: Session):
    """通过提取码获取文件记录"""
    return db.query(File).filter(File.extract_code == extract_code).first()


def get_file_by_delete_code(delete_code: str, db: Session):
    """通过删除码获取文件记录"""
    return db.query(File).filter(File.delete_code == delete_code).first()


def delete_file_record(file_record: File, db: Session, delete_from_disk: bool = True) -> bool:
    """删除文件记录和可选的磁盘文件"""
    upload_folder = get_config('upload_folder', 'uploads', db)
    
    try:
        if delete_from_disk:
            file_path = os.path.join(upload_folder, file_record.filename_on_disk)
            if os.path.exists(file_path):
                os.remove(file_path)
        
        db.delete(file_record)
        db.commit()
        return True
    except Exception as e:
        print(f"删除文件失败: {e}")
        db.rollback()
        return False


def increment_download_count(file_record: File, db: Session) -> bool:
    """增加下载计数"""
    try:
        # 使用SQL表达式进行原子更新 (竞争条件：多个并发下载可能超过max_downloads)
        result = db.query(File).filter(
            File.id == file_record.id,
            File.current_downloads < File.max_downloads
        ).update(
            {File.current_downloads: File.current_downloads + 1},
            synchronize_session=False
        )
        db.commit()
        return result > 0
    except Exception as e:
        print(f"更新下载次数失败: {e}")
        db.rollback()
        return False


def check_file_validity(file_record: File, db: Session) -> tuple:
    """检查文件有效性"""
    # 检查文件是否过期
    if datetime.now() > file_record.expires_at:
        return False, "文件已过期"
    
    # 检查下载次数限制
    if file_record.current_downloads >= file_record.max_downloads:
        return False, "已达到最大下载次数"
    
    # 检查文件是否真实存在
    upload_folder = get_config('upload_folder', 'uploads', db)
    file_path = os.path.join(upload_folder, file_record.filename_on_disk)
    if not os.path.exists(file_path):
        # 如果文件不存在，清理数据库记录
        db.delete(file_record)
        db.commit()
        return False, "文件不存在"
    
    return True, None


def get_file_path(file_record: File, db: Session) -> str:
    """获取文件完整路径"""
    upload_folder = get_config('upload_folder', 'uploads', db)
    return os.path.join(upload_folder, file_record.filename_on_disk)