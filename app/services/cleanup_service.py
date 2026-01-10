import os
import time
from datetime import datetime
from typing import List, Tuple
from sqlalchemy.orm import Session

from ..models import File
from ..config import get_config


def cleanup_expired_and_limit_reached_files(db: Session) -> Tuple[int, List[str]]:
    """清理过期和达到下载限制的文件"""
    now = datetime.now()
    files_to_delete = []
    upload_folder = get_config('upload_folder', 'uploads', db)
    
    # 查找所有需要删除的文件
    all_files = db.query(File).all()
    for file_record in all_files:
        should_delete = False
        reason = ""
        
        # 检查是否过期
        if now > file_record.expires_at:
            should_delete = True
            reason = "分享时限已到"
        
        # 检查是否达到下载次数限制
        elif file_record.current_downloads >= file_record.max_downloads:
            should_delete = True
            reason = "达到最大下载次数"
        
        if should_delete:
            files_to_delete.append((file_record, reason))
    
    # 删除文件和数据库记录
    deleted_count = 0
    deleted_files = []
    
    for file_record, reason in files_to_delete:
        try:
            file_path = os.path.join(upload_folder, file_record.filename_on_disk)
            if os.path.exists(file_path):
                os.remove(file_path)
                print(f"删除文件: {file_record.original_filename} (原因: {reason})")
                deleted_files.append(f"{file_record.original_filename} ({reason})")
            
            db.delete(file_record)
            deleted_count += 1
        except Exception as e:
            print(f"删除文件 {file_record.original_filename} 时出错: {e}")
    
    if files_to_delete:
        db.commit()
        print(f"清理完成，共删除 {deleted_count} 个文件")
    
    return deleted_count, deleted_files


def cleanup_orphaned_files(db: Session) -> Tuple[int, List[str]]:
    """清理孤立文件（在磁盘上但不在数据库中的文件）"""
    upload_folder = get_config('upload_folder', 'uploads', db)
    cleanup_count = 0
    cleaned_files = []
    
    if not os.path.exists(upload_folder):
        return 0, []
    
    # 获取数据库中的所有文件
    all_files = db.query(File).all()
    db_files = set(f.filename_on_disk for f in all_files)
    
    # 获取磁盘上的所有文件
    disk_files = set(os.listdir(upload_folder))
    
    # 找出孤立文件
    orphaned_files = disk_files - db_files
    
    for orphaned_file in orphaned_files:
        file_path = os.path.join(upload_folder, orphaned_file)
        try:
            os.remove(file_path)
            cleanup_count += 1
            cleaned_files.append(orphaned_file)
            print(f"清理孤立文件: {orphaned_file}")
        except Exception as e:
            print(f"清理文件 {orphaned_file} 时出错: {e}")
    
    return cleanup_count, cleaned_files


def cleanup_orphaned_logos(db: Session) -> Tuple[int, List[str]]:
    """清理孤立的LOGO文件"""
    img_folder = os.path.join('static', 'img')
    cleanup_count = 0
    cleaned_files = []
    
    if not os.path.exists(img_folder):
        return 0, []
    
    current_logo_url = get_config('logo_url', '', db)
    current_logo_name = current_logo_url.split('/')[-1] if current_logo_url else ''
    
    for img_file in os.listdir(img_folder):
        # 只清理 logo_ 开头的文件，避免误删其他图片
        if img_file.startswith('logo_') and img_file != current_logo_name:
            img_path = os.path.join(img_folder, img_file)
            try:
                os.remove(img_path)
                cleanup_count += 1
                cleaned_files.append(img_file)
                print(f"清理孤立LOGO: {img_file}")
            except Exception as e:
                print(f"清理LOGO {img_file} 时出错: {e}")
    
    return cleanup_count, cleaned_files


def startup_cleanup(db: Session) -> dict:
    """启动时清理孤立文件"""
    results = {
        'orphaned_db_records': 0,
        'orphaned_files': 0,
        'deleted_records': 0
    }
    
    try:
        # 检查数据库中的文件是否都存在
        all_files = db.query(File).all()
        upload_folder = get_config('upload_folder', 'uploads', db)
        
        for file_record in all_files:
            file_path = os.path.join(upload_folder, file_record.filename_on_disk)
            if not os.path.exists(file_path):
                print(f"发现孤立的数据库记录: {file_record.original_filename}，文件不存在，删除记录")
                db.delete(file_record)
                results['orphaned_db_records'] += 1
        
        # 检查uploads目录中的文件是否都有数据库记录
        if os.path.exists(upload_folder):
            disk_files = set(os.listdir(upload_folder))
            db_files = set(f.filename_on_disk for f in all_files)
            orphaned_files = disk_files - db_files - {'.gitkeep'} #占位文件
            
            for orphaned_file in orphaned_files:
                file_path = os.path.join(upload_folder, orphaned_file)
                try:
                    os.remove(file_path)
                    results['orphaned_files'] += 1
                    print(f"发现孤立的文件: {orphaned_file}，删除文件")
                except Exception as e:
                    print(f"删除孤立文件 {orphaned_file} 时出错: {e}")
        
        if results['orphaned_db_records'] > 0 or results['orphaned_files'] > 0:
            db.commit()
            print("启动清理完成")
        
        return results
        
    except Exception as e:
        print(f"启动清理时出错: {e}")
        return results


def get_file_stats(db: Session) -> dict:
    """获取文件统计信息"""
    total_files = db.query(File).count()
    active_files = db.query(File).filter(
        File.expires_at > datetime.now(),
        File.current_downloads < File.max_downloads
    ).count()
    expired_files = db.query(File).filter(File.expires_at <= datetime.now()).count()
    limit_reached_files = db.query(File).filter(
        File.current_downloads >= File.max_downloads
    ).count()
    
    # 计算总文件大小（只计算uploads文件夹）
    upload_folder = get_config('upload_folder', 'uploads', db)
    total_size = 0
    if os.path.exists(upload_folder):
        for root, dirs, files in os.walk(upload_folder):
            for file in files:
                file_path = os.path.join(root, file)
                if os.path.exists(file_path):
                    total_size += os.path.getsize(file_path)
    
    # 计算LOGO文件大小和数量
    img_folder = os.path.join('static', 'img')
    logo_count = 0
    logo_size = 0
    if os.path.exists(img_folder):
        for img_file in os.listdir(img_folder):
            if img_file.startswith('logo_'):
                logo_count += 1
                img_path = os.path.join(img_folder, img_file)
                if os.path.exists(img_path):
                    logo_size += os.path.getsize(img_path)
    
    # 格式化文件大小
    def format_size(size):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"
    
    return {
        'total_files': total_files,
        'active_files': active_files,
        'expired_files': expired_files,
        'limit_reached_files': limit_reached_files,
        'total_size': format_size(total_size),
        'upload_folder': upload_folder,
        'logo_count': logo_count,
        'logo_size': format_size(logo_size),
        'img_folder': img_folder
    }