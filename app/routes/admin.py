from fastapi import APIRouter, Depends, HTTPException, UploadFile, status, Request, Response, Cookie
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import Optional
import os
import shutil
from datetime import datetime
import logging
import uuid

from ..models import File
from ..database import get_db
from ..dependencies import is_ip_allowed, require_admin, get_client_ip, ip_access_control
from ..config import get_config, set_config, update_configs, init_default_configs, DEFAULT_CONFIGS
from ..services.session_service import create_admin_token, validate_admin_password,verify_admin_token
from ..services.cleanup_service import (
    cleanup_orphaned_files, 
    cleanup_orphaned_logos,
    get_file_stats,
    startup_cleanup
)
from ..services.ip_service import (
    get_ip_rules,
    add_ip_rule,
    delete_ip_rule,
    toggle_ip_rule,
    update_ip_config,
    get_ip_config,
)
from ..schemas import (
    AdminLoginRequest, 
    AdminLoginResponse,
    ConfigResponse,
    StatsResponse,
    CleanupResponse,
    ResetRequest,
    ResetResponse,
    LogoUploadResponse,
    IPAccessAddRequest,
    IPAccessToggleRequest,
    IPAccessDeleteRequest,
    IPAccessConfigUpdateRequest,
    IPAccessDataResponse,
    CurrentIPResponse,
    ErrorResponse,
    SuccessResponse
)

router = APIRouter(tags=["admin"])


@router.post("/admin/login")
async def admin_login(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    """管理员登录 -支持表单和JSON"""
    templates = Jinja2Templates(directory="templates")
    is_api_call = False
    
    try:
        # 尝试解析JSON或表单数据
        try:
            data = await request.json()
            password = data.get("password")
            is_api_call = True
        except:
            # 如果不是JSON，尝试表单
            form_data = await request.form()
            password = form_data.get("password")
            is_api_call = False
        
        if not password:
            if is_api_call:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="密码不能为空"
                )
            else:
                # 返回登录页面，显示错误
                return templates.TemplateResponse("admin_login.html", {
                    "request": request,
                    "error": "请输入密码"
                })
        
        admin_password = get_config('admin_password', 'admin123', db)
        
        if validate_admin_password(password, admin_password):
            token = create_admin_token()
            
            if is_api_call:
                # API调用返回JSON - 设置可被JS读取的cookie
                response.set_cookie(
                    key="admin_token",
                    value=token,
                    httponly=False,  # 允许JavaScript读取
                    secure=False,
                    samesite="lax",
                    max_age=3600,
                    path="/"
                )
                return AdminLoginResponse(success=True, message="登录成功")
            else:
                # 表单提交重定向到管理页面
                redirect_response = RedirectResponse("/admin", status_code=status.HTTP_302_FOUND)
                redirect_response.set_cookie(
                    key="admin_token",
                    value=token,
                    httponly=False,  # 允许JavaScript读取
                    secure=False,
                    samesite="lax",
                    max_age=3600,
                    path="/"
                )
                return redirect_response
        else:
            if is_api_call:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="密码错误"
                )
            else:
                # 返回登录页面，显示错误
                return templates.TemplateResponse("admin_login.html", {
                    "request": request,
                    "error": "密码错误"
                })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"登录处理出错: {e}")
        if is_api_call:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"登录失败: {str(e)}"
            )
        else:
            return templates.TemplateResponse("admin_login.html", {
                "request": request,
                "error": f"登录失败: {str(e)}"
            })


@router.get("/admin")
async def admin_page_html(request: Request, response: Response):
    """管理页面 - HTML版本"""
    # 检查管理员登录状态
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        return RedirectResponse("/admin/login", status_code=status.HTTP_302_FOUND)
    
    if not verify_admin_token(admin_token):
        return RedirectResponse("/admin/login", status_code=status.HTTP_302_FOUND)
    
    templates = Jinja2Templates(directory="templates")
    try:
        return templates.TemplateResponse("admin.html", {"request": request})
    except Exception as e:
        logger.error(f"渲染管理页面时出错: {e}")
        return HTMLResponse("""
        <html>
            <head><title>管理后台</title></head>
            <body>
                <h1>管理后台</h1>
                <p>模板加载失败</p>
                <p><a href="/admin/login">返回登录</a></p>
            </body>
        </html>
        """)


@router.get("/admin/login")
async def admin_login_page_html(request: Request):
    """管理登录页面 - HTML版本"""
    templates = Jinja2Templates(directory="templates")
    try:
        return templates.TemplateResponse("admin_login.html", {"request": request})
    except Exception as e:
        logger.error(f"渲染登录页面时出错: {e}")
        return HTMLResponse("""
        <html>
            <head><title>管理登录</title></head>
            <body>
                <h1>管理登录</h1>
                <p>模板加载失败，请检查模板文件</p>
            </body>
        </html>
        """)


@router.get("/admin/logout")
async def admin_logout_html(request: Request, response: Response):
    """管理员登出 - HTML页面版本"""
    response.delete_cookie(key="admin_token", path="/")
    return RedirectResponse("/", status_code=status.HTTP_302_FOUND)


@router.post("/admin/logout")
async def admin_logout(response: Response):
    """管理员登出 - API版本"""
    response.delete_cookie(key="admin_token", path="/")
    return {"message": "登出成功"}


@router.get("/admin/ip-access")
async def admin_ip_access_page_html(request: Request, response: Response):
    """IP访问控制页面 - HTML版本"""
    # 检查管理员登录状态
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        return RedirectResponse("/admin/login", status_code=status.HTTP_302_FOUND)
    
    if not verify_admin_token(admin_token):
        return RedirectResponse("/admin/login", status_code=status.HTTP_302_FOUND)
    
    templates = Jinja2Templates(directory="templates")
    try:
        return templates.TemplateResponse("admin_ip.html", {"request": request})
    except Exception as e:
        logger.error(f"渲染IP访问控制页面时出错: {e}")
        return HTMLResponse("""
        <html>
            <head><title>IP访问控制</title></head>
            <body>
                <h1>IP访问控制</h1>
                <p>模板加载失败</p>
                <p><a href="/admin">返回管理后台</a></p>
            </body>
        </html>
        """)


@router.get("/admin/config", dependencies=[Depends(require_admin)])
async def get_config_data(db: Session = Depends(get_db)):
    """获取所有配置"""
    configs = get_all_configs(db)
    return configs


@router.post("/admin/config", response_model=ConfigResponse, dependencies=[Depends(require_admin)])
async def update_config_data(config_data: dict, db: Session = Depends(get_db)):
    """更新配置"""
    try:
        update_configs(config_data, db)
        return ConfigResponse(success=True)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"配置更新失败: {str(e)}"
        )


@router.post("/admin/upload-logo", response_model=LogoUploadResponse, dependencies=[Depends(require_admin)])
async def upload_logo(
    logo: Optional[UploadFile] = None,
    db: Session = Depends(get_db)
):
    """上传Logo"""
    if not logo or logo.filename == '':
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="没有选择文件"
        )
    
    # 检查文件类型
    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif'}
    file_extension = logo.filename.rsplit('.', 1)[1].lower() if '.' in logo.filename else ''
    if file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="只允许上传图片文件"
        )
    
    # 生成唯一文件名
    unique_filename = f"logo_{uuid.uuid4().hex}.{file_extension}"
    
    # 使用 static/img 目录
    img_folder = os.path.join('static', 'img')
    if not os.path.exists(img_folder):
        os.makedirs(img_folder)
    
    # 保存文件到 static/img
    file_path = os.path.join(img_folder, unique_filename)
    try:
        content = await logo.read()
        with open(file_path, 'wb') as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存Logo失败: {str(e)}"
        )
    
    # 更新配置，使用静态文件路径
    logo_url = f"/static/img/{unique_filename}"
    set_config('logo_url', logo_url, db)
    
    return LogoUploadResponse(success=True, logo_url=logo_url)


@router.post("/admin/cleanup", response_model=CleanupResponse, dependencies=[Depends(require_admin)])
async def cleanup_files(db: Session = Depends(get_db)):
    """手动清理孤立文件"""
    try:
        cleanup_count1, _ = cleanup_orphaned_files(db)
        cleanup_count2, _ = cleanup_orphaned_logos(db)
        
        total_count = cleanup_count1 + cleanup_count2
        
        return CleanupResponse(success=True, cleanup_count=total_count)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"清理失败: {str(e)}"
        )


@router.post("/admin/reset", response_model=ResetResponse, dependencies=[Depends(require_admin)])
async def reset_system(reset_data: ResetRequest, db: Session = Depends(get_db)):
    """重置系统"""
    admin_password = get_config('admin_password', 'admin123', db)
    
    if reset_data.confirm_password != admin_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="确认密码错误"
        )
    
    try:
        # 清空所有文件记录
        db.query(File).delete()
        
        # 重置配置为默认值（除了管理员密码）
        for key, value in DEFAULT_CONFIGS.items():
            if key != 'admin_password':
                set_config(key, value, db)
        
        # 清理上传文件夹
        upload_folder = get_config('upload_folder', 'uploads', db)
        if os.path.exists(upload_folder):
            shutil.rmtree(upload_folder)
            os.makedirs(upload_folder)
        
        # 清理 static/img 文件夹中的LOGO文件
        img_folder = os.path.join('static', 'img')
        if os.path.exists(img_folder):
            for img_file in os.listdir(img_folder):
                if img_file.startswith('logo_'):
                    img_path = os.path.join(img_folder, img_file)
                    try:
                        os.remove(img_path)
                    except Exception as e:
                        print(f"删除LOGO {img_file} 时出错: {e}")
        
        db.commit()
        
        return ResetResponse(success=True)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"重置失败: {str(e)}"
        )


@router.get("/admin/stats", response_model=StatsResponse, dependencies=[Depends(require_admin)])
async def get_stats(db: Session = Depends(get_db)):
    """获取统计信息"""
    try:
        stats = get_file_stats(db)
        return StatsResponse(**stats)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取统计信息失败: {str(e)}"
        )


@router.route("/admin/ip-access", methods=["GET", "POST"])
async def admin_ip_access(
    request: Request,
    db: Session = Depends(get_db),
    admin_auth: bool = Depends(require_admin)
):
    """IP访问控制管理"""
    if request.method == "GET":
        # 返回HTML页面
        # 在FastAPI中，我们需要返回HTML内容或使用模板
        # 这里返回一个简单的JSON响应，实际使用时可以集成Jinja2模板
        return {"message": "IP访问控制页面", "note": "使用POST请求进行操作"}
    
    elif request.method == "POST":
        # 处理AJAX请求
        try:
            data = await request.json()
        except:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无效的JSON数据"
            )
        
        action = data.get('action')
        
        if action == 'add':
            ip_range = data.get('ip_range', '').strip()
            access_type = data.get('access_type')
            description = data.get('description', '')
            
            success, message = add_ip_rule(ip_range, access_type, description, db)
            
            if success:
                return {"success": True, "message": message}
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=message
                )
        
        elif action == 'delete':
            rule_id = data.get('rule_id')
            if not rule_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="规则ID不能为空"
                )
            
            success, message = delete_ip_rule(rule_id, db)
            
            if success:
                return {"success": True, "message": message}
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=message
                )
        
        elif action == 'toggle':
            rule_id = data.get('rule_id')
            if not rule_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="规则ID不能为空"
                )
            
            success, message = toggle_ip_rule(rule_id, db)
            
            if success:
                return {"success": True, "message": message}
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=message
                )
        
        elif action == 'update_config':
            enabled = data.get('enabled', False)
            default_policy = data.get('default_policy', 'allow')
            log_access = data.get('log_access', True)
            
            success, message = update_ip_config(enabled, default_policy, log_access, db)
            
            if success:
                return {"success": True, "message": message}
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=message
                )
        
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="未知操作"
            )


@router.get("/admin/ip-access-data", response_model=IPAccessDataResponse, dependencies=[Depends(require_admin)])
async def get_ip_access_data(db: Session = Depends(get_db)):
    """获取IP访问控制数据"""
    rules = get_ip_rules(db)
    config = get_ip_config(db)
    
    rules_list = []
    for rule in rules:
        rules_list.append({
            'id': rule.id,
            'ip_address': rule.ip_address,
            'ip_range': rule.ip_range,
            'access_type': rule.access_type,
            'description': rule.description,
            'created_at': rule.created_at.isoformat() if rule.created_at else None,
            'is_active': rule.is_active
        })
    
    return IPAccessDataResponse(
        rules=rules_list,
        enabled=config['enabled'],
        default_policy=config['default_policy'],
        log_access=config['log_access']
    )


@router.get("/admin/current-ip", response_model=CurrentIPResponse, dependencies=[Depends(require_admin)])
async def get_current_ip(request: Request, db: Session = Depends(get_db)):
    """获取当前客户端IP信息"""
    client_ip = get_client_ip(request)
    is_allowed = is_ip_allowed(client_ip, db)
    
    return CurrentIPResponse(
        current_ip=client_ip,
        is_allowed=is_allowed
    )


# 配置日志
logger = logging.getLogger(__name__)

# 辅助函数：获取所有配置
def get_all_configs(db: Session) -> dict:
    """获取所有配置"""
    configs = {}
    for key in DEFAULT_CONFIGS.keys():
        configs[key] = get_config(key, db=db)
    return configs