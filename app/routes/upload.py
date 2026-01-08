from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..dependencies import ip_access_control
from ..services.file_service import save_uploaded_file
from ..schemas import FileUploadResponse, ErrorResponse

router = APIRouter(tags=["upload"])


@router.post(
    "/upload",
    response_model=FileUploadResponse,
    responses={
        400: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        500: {"model": ErrorResponse}
    },
    dependencies=[Depends(ip_access_control)]
)
async def upload_file(
    file: UploadFile = File(...),
    max_downloads: Optional[int] = Form(10),
    expire_hours: Optional[int] = Form(72),
    note: Optional[str] = Form(None),
    share_to_square: Optional[str] = Form(None),
    extract_code: Optional[str] = Form(None),  # 新增：可选的预生成取件码
    db: Session = Depends(get_db)
):
    """
    上传文件接口
    
    - **file**: 要上传的文件
    - **max_downloads**: 最大下载次数 (1-1000)，默认10
    - **expire_hours**: 过期时间(小时) (1-720)，默认72
    - **note**: 备注信息（可选）
    - **share_to_square**: 是否分享到文件广场（可选）
    - **extract_code**: 预生成的取件码（可选，如果不提供则自动生成）
    """
    try:
        result = await save_uploaded_file(
            file,
            max_downloads,
            expire_hours,
            db,
            note=note,
            share_to_square=share_to_square == 'true',
            extract_code=extract_code  # 传递预生成的取件码
        )
        
        return FileUploadResponse(
            success=True,
            extract_code=result['extract_code'],
            delete_code=result['delete_code'],
            filename=result['filename']
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"上传失败: {str(e)}"
        )