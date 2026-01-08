import base64
from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from fastapi.responses import FileResponse,StreamingResponse

import os
from ..database import get_db
from ..dependencies import ip_access_control
from ..services.file_service import (
    get_file_by_extract_code, 
    get_file_by_delete_code,
    check_file_validity,
    increment_download_count,
    delete_file_record,
    get_file_path
)
from ..schemas import FileInfoResponse, DownloadResponse, ErrorResponse

router = APIRouter(tags=["download"])


@router.get(
    "/d/{code}",
    responses={
        404: {"model": ErrorResponse},
        410: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    },
    dependencies=[Depends(ip_access_control)]
)
async def download_or_delete_file(
    code: str,
    response: Response,
    db: Session = Depends(get_db)
):
    """
    下载或删除文件接口
    
    - **code**: 提取码或删除码
    """
    # 先检查是否是删除码
    file_record = get_file_by_delete_code(code, db)
    if file_record:
        # 删除文件
        success = delete_file_record(file_record, db, delete_from_disk=True)
        if success:
            # 返回JSON响应而不是直接返回字典，确保正确的响应格式
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=200,
                content={"message": "文件删除成功"}
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="文件删除失败"
            )
    
    # 如果不是删除码，检查是否是提取码
    file_record = get_file_by_extract_code(code, db)
    if not file_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="无效的提取码或删除码"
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
    
    # 增加下载计数
    if not increment_download_count(file_record, db):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="已达到最大下载次数"
        )
    
    # 返回文件
    file_path = get_file_path(file_record, db)
    
    # 方案1: 使用纯ASCII文件名，避免编码问题
    # 生成一个安全的文件名，使用原始文件的扩展名
    import uuid
    original_filename = file_record.original_filename
    file_ext = original_filename.split('.')[-1] if '.' in original_filename else ''
    safe_filename = f"file_{uuid.uuid4().hex[:8]}"
    if file_ext:
        safe_filename = f"{safe_filename}.{file_ext}"
    
    # 构建简单的 Content-Disposition 头
    content_disposition = f'attachment; filename="{safe_filename}"'

    # 将原始文件名进行 Base64 编码（UTF-8 -> Base64）
    # Base64 只包含 ASCII 字符，可以被 latin-1 编码
    encoded_original_filename = base64.b64encode(original_filename.encode('utf-8')).decode('ascii')
    
    # 使用 StreamingResponse 替代 FileResponse，提供更多控制
    def file_iterator():
        with open(file_path, "rb") as file:
            while chunk := file.read(8192):
                yield chunk
    
    return StreamingResponse(
        file_iterator(),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": content_disposition,
            "X-Original-Filename": encoded_original_filename  # 通过自定义header传递原始文件名
        }
    )

@router.get(
    "/file-info/{code}",
    response_model=FileInfoResponse,
    responses={
        404: {"model": ErrorResponse},
        410: {"model": ErrorResponse},
        409: {"model": ErrorResponse}
    },
    dependencies=[Depends(ip_access_control)]
)
async def get_file_info(code: str, db: Session = Depends(get_db)):
    """
    获取文件信息接口
    
    - **code**: 提取码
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
    
    return FileInfoResponse(filename=file_record.original_filename)