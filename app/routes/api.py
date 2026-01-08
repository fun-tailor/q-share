from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from ..database import get_db
from ..dependencies import ip_access_control
from ..services.file_service import get_file_by_extract_code, check_file_validity,get_file_path
from ..models import File
from ..config import get_config

router = APIRouter(tags=["api"])

# preview_file 远期，要支持 StreamingResponse 更大文件的流式传输


@router.get("/api/receive/{code}", dependencies=[Depends(ip_access_control)])
async def get_file_info_by_code(code: str, db: Session = Depends(get_db)):
    """
    通过取件码获取文件信息（用于接收面板显示）
    """
    file_record = get_file_by_extract_code(code, db)
    if not file_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="无效的提取码"
        )
    
    # 检查文件有效性
    is_valid, error_msg = check_file_validity(file_record, db)
    if not is_valid:
        status_code = status.HTTP_404_NOT_FOUND
        if "过期" in error_msg:
            status_code = status.HTTP_410_GONE
        elif "下载次数" in error_msg:
            status_code = status.HTTP_409_CONFLICT
        
        raise HTTPException(status_code=status_code, detail=error_msg)
    
    # 计算剩余信息
    remaining_downloads = file_record.max_downloads - file_record.current_downloads
    remaining_time = file_record.expires_at - datetime.now()
    remaining_hours = int(remaining_time.total_seconds() / 3600)
    
    if remaining_hours < 0:
        remaining_time_str = "已过期"
    elif remaining_hours < 24:
        remaining_time_str = f"{remaining_hours}小时"
    else:
        remaining_days = remaining_hours // 24
        remaining_time_str = f"{remaining_days}天"
    
    # 判断文件类型
    filename = file_record.original_filename.lower()
    file_type = 'other'
    if filename.endswith(('.jpg', '.jpeg', '.png', '.gif')):
        file_type = 'image'
    elif filename.endswith(('.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt')):
        file_type = 'document'
    elif filename.endswith(('.zip', '.rar', '.7z')):
        file_type = 'archive'
    elif filename.endswith(('.mp4', '.avi', '.mov')):
        file_type = 'video'
    elif filename.endswith(('.mp3', '.wav')):
        file_type = 'audio'
    
    return {
        "success": True,
        "file": {
            "name": file_record.original_filename,
            "size": file_record.file_size,
            "note": file_record.note,
            "remaining_downloads": remaining_downloads if remaining_downloads > 0 else "已用完",
            "remaining_time": remaining_time_str,
            "download_url": f"/d/{code}",
            "preview_url": f"/api/preview/{file_record.id}",
            "type": file_type
        }
    }


@router.get("/api/files/public", dependencies=[Depends(ip_access_control)])
async def get_public_files(db: Session = Depends(get_db)):
    """
    获取公开分享的文件列表（文件广场）
    """
    try:
        # 获取分享到文件广场的文件
        public_files = db.query(File).filter(
            File.share_to_square == True,
            File.expires_at > datetime.now(),
            File.current_downloads < File.max_downloads
        ).order_by(File.created_at.desc()).limit(20).all()
        
        result = []
        for file in public_files:
            # 判断文件类型
            filename = file.original_filename.lower()
            file_type = 'other'
            if filename.endswith(('.jpg', '.jpeg', '.png', '.gif')):
                file_type = 'image'
            elif filename.endswith(('.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt')):
                file_type = 'document'
            elif filename.endswith(('.zip', '.rar', '.7z')):
                file_type = 'archive'
            elif filename.endswith(('.mp4', '.avi', '.mov')):
                file_type = 'video'
            elif filename.endswith(('.mp3', '.wav')):
                file_type = 'audio'
            
            result.append({
                "id": file.id,
                "name": file.original_filename,
                "size": file.file_size,
                "uploaded_at": file.created_at.isoformat(),
                "type": file_type,
                "extract_code": file.extract_code,
                "expires_at": file.expires_at.isoformat(),  # 添加过期时间
                "max_downloads": file.max_downloads  # 添加最大下载次数
            })
        
        return result
    except Exception as e:
        return []


@router.get("/api/delete-check/{code}", dependencies=[Depends(ip_access_control)])
async def check_delete_code(code: str, db: Session = Depends(get_db)):
    """
    检查删除码并返回文件信息（用于删除前确认）
    """
    from ..services.file_service import get_file_by_delete_code
    
    file_record = get_file_by_delete_code(code, db)
    if not file_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="无效的删除码"
        )
    
    # 判断文件类型
    filename = file_record.original_filename.lower()
    file_type = 'other'
    if filename.endswith(('.jpg', '.jpeg', '.png', '.gif')):
        file_type = 'image'
    elif filename.endswith(('.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt')):
        file_type = 'document'
    elif filename.endswith(('.zip', '.rar', '.7z')):
        file_type = 'archive'
    elif filename.endswith(('.mp4', '.avi', '.mov')):
        file_type = 'video'
    elif filename.endswith(('.mp3', '.wav')):
        file_type = 'audio'
    
    return {
        "success": True,
        "file": {
            "name": file_record.original_filename,
            "size": file_record.file_size,
            "type": file_type
        }
    }


@router.get("/api/preview/{file_id}", dependencies=[Depends(ip_access_control)])
async def preview_file(file_id: int, db: Session = Depends(get_db)):
    """
    文件预览接口（支持图片、视频和音频预览）
    """
    file_record = db.query(File).filter(File.id == file_id).first()
    if not file_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在"
        )
    
    # 检查文件有效性
    is_valid, error_msg = check_file_validity(file_record, db)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_msg
        )
    
    # 检查文件类型
    filename = file_record.original_filename.lower()
    if filename.endswith(('.jpg', '.jpeg', '.png', '.gif')):
        # 图片预览
        file_path = get_file_path(file_record, db)
        
        media_type = 'image/jpeg'
        if filename.endswith('.png'):
            media_type = 'image/png'
        elif filename.endswith('.gif'):
            media_type = 'image/gif'
        
        return FileResponse(file_path, media_type=media_type)
    elif filename.endswith('.mp4'):
        # 视频预览（仅支持MP4）
        file_path = get_file_path(file_record, db)
        
        return FileResponse(file_path, media_type='video/mp4')
    elif filename.endswith(('.mp3', '.wav')):
        # 音频预览
        file_path = get_file_path(file_record, db)
        
        media_type = 'audio/mpeg' if filename.endswith('.mp3') else 'audio/wav'
        return FileResponse(file_path, media_type=media_type)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该文件类型不支持预览"
        )


@router.get("/admin/config")
async def get_system_config(db: Session = Depends(get_db)):
    """
    获取系统配置（用于前端限制显示）
    """
    return {
        "max_upload_size": get_config('max_upload_size', '500', db),
        "max_downloads": get_config('max_downloads', '10', db),
        "max_expire_hours": get_config('max_expire_hours', '72', db),
        "allowed_extensions": get_config('allowed_extensions', '', db)
    }