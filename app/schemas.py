from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime


# 文件上传相关模式
class FileUploadResponse(BaseModel):
    """文件上传响应模式"""
    success: bool
    extract_code: str
    delete_code: str
    filename: str


class FileUploadRequest(BaseModel):
    """文件上传请求模式"""
    max_downloads: Optional[int] = Field(default=10, ge=1, le=1000)
    expire_hours: Optional[int] = Field(default=72, ge=1, le=720)


# 文件信息相关模式
class FileInfoResponse(BaseModel):
    """文件信息响应模式"""
    filename: str


class DownloadResponse(BaseModel):
    """下载响应模式"""
    message: str


# 管理员认证相关模式
class AdminLoginRequest(BaseModel):
    """管理员登录请求模式"""
    password: str


class AdminLoginResponse(BaseModel):
    """管理员登录响应模式"""
    success: bool
    message: str


# 配置相关模式
class ConfigItem(BaseModel):
    """配置项模式"""
    key: str
    value: str


class ConfigUpdateRequest(BaseModel):
    """配置更新请求模式"""
    site_title: Optional[str] = None
    site_subtitle: Optional[str] = None
    logo_url: Optional[str] = None
    max_upload_size: Optional[str] = None
    allowed_extensions: Optional[str] = None
    max_downloads: Optional[str] = None
    max_expire_hours: Optional[str] = None
    footer_text: Optional[str] = None
    header_text: Optional[str] = None
    admin_password: Optional[str] = None
    upload_folder: Optional[str] = None
    ip_access_enabled: Optional[str] = None
    default_access_policy: Optional[str] = None
    log_ip_access: Optional[str] = None


class ConfigResponse(BaseModel):
    """配置响应模式"""
    success: bool


# 统计信息相关模式
class StatsResponse(BaseModel):
    """统计信息响应模式"""
    total_files: int
    active_files: int
    expired_files: int
    limit_reached_files: int
    total_size: str
    upload_folder: str
    logo_count: int
    logo_size: str
    img_folder: str


# IP访问控制相关模式
class IPAccessRule(BaseModel):
    """IP访问控制规则模式"""
    id: Optional[int] = None
    ip_address: str
    ip_range: str
    access_type: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None
    is_active: bool = True
    
    @validator('access_type')
    def validate_access_type(cls, v):
        if v not in ['whitelist', 'blacklist']:
            raise ValueError('access_type must be whitelist or blacklist')
        return v


class IPAccessAddRequest(BaseModel):
    """添加IP访问规则请求模式"""
    ip_range: str
    access_type: str
    description: Optional[str] = None
    
    @validator('access_type')
    def validate_access_type(cls, v):
        if v not in ['whitelist', 'blacklist']:
            raise ValueError('access_type must be whitelist or blacklist')
        return v


class IPAccessToggleRequest(BaseModel):
    """切换IP访问规则状态请求模式"""
    rule_id: int


class IPAccessDeleteRequest(BaseModel):
    """删除IP访问规则请求模式"""
    rule_id: int


class IPAccessConfigUpdateRequest(BaseModel):
    """更新IP访问控制配置请求模式"""
    enabled: bool
    default_policy: str
    log_access: bool
    
    @validator('default_policy')
    def validate_default_policy(cls, v):
        if v not in ['allow', 'deny']:
            raise ValueError('default_policy must be allow or deny')
        return v


class IPAccessDataResponse(BaseModel):
    """IP访问控制数据响应模式"""
    rules: List[IPAccessRule]
    enabled: bool
    default_policy: str
    log_access: bool


class CurrentIPResponse(BaseModel):
    """当前IP信息响应模式"""
    current_ip: str
    is_allowed: bool


# 清理和重置相关模式
class CleanupResponse(BaseModel):
    """清理响应模式"""
    success: bool
    cleanup_count: int


class ResetRequest(BaseModel):
    """重置请求模式"""
    confirm_password: str


class ResetResponse(BaseModel):
    """重置响应模式"""
    success: bool


# Logo上传相关模式
class LogoUploadResponse(BaseModel):
    """Logo上传响应模式"""
    success: bool
    logo_url: str


# 通用响应模式
class SuccessResponse(BaseModel):
    """成功响应模式"""
    success: bool
    message: Optional[str] = None


class ErrorResponse(BaseModel):
    """错误响应模式"""
    error: str