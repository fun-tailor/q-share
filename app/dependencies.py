from fastapi import Depends, Request, HTTPException, status, Cookie
from typing import Optional
import ipaddress
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
import secrets
from jose import JWTError, jwt

from .database import get_db
from .models import IPAccessControl
from .config import get_config

# JWT配置
SECRET_KEY = secrets.token_hex(32)  # 动态生成的密钥
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # expire 默认时间(minute)

#考虑
# SECRET_KEY = os.getenv('JWT_SECRET_KEY', secrets.token_hex(32))

def get_client_ip(request: Request) -> str:
    """获取客户端真实IP地址"""
    # 检查各种可能的代理头
    ip_headers = [
        'x-forwarded-for',
        'x-real-ip',
        'client-ip',
        'x-forwarded',
        'x-cluster-client-ip',
        'forwarded-for',
        'forwarded',
        'remote-addr'
    ]
    
    for header in ip_headers:
        ip = request.headers.get(header)
        if ip:
            # 如果有多个IP，取第一个
            if ',' in ip:
                ip = ip.split(',')[0].strip()
            return ip
    
    # 如果没有代理头，使用REMOTE_ADDR
    client_ip = request.client.host if request.client else 'unknown'
    return client_ip


def  _is_ip_allowed_logic(client_ip: str, db: Session):
    
    # 检查是否启用IP访问控制
    ip_access_enabled = get_config('ip_access_enabled', 'false', db)
    if ip_access_enabled != 'true':
        return True
    
    try:
        client_ip_obj = ipaddress.ip_address(client_ip)
        default_policy = get_config('default_access_policy', 'allow', db)
        
        # 检查黑名单
        blacklist_entries = db.query(IPAccessControl).filter(
            IPAccessControl.access_type == 'blacklist',
            IPAccessControl.is_active == True
        ).all()
        
        for entry in blacklist_entries:
            try:
                network = ipaddress.ip_network(entry.ip_range, strict=False)
                if client_ip_obj in network:
                    if get_config('log_ip_access', 'true', db) == 'true':
                        print(f"IP {client_ip} 被黑名单拒绝: {entry.ip_range}")
                    return False
            except ValueError:
                continue
        
        # 检查白名单
        whitelist_entries = db.query(IPAccessControl).filter(
            IPAccessControl.access_type == 'whitelist',
            IPAccessControl.is_active == True
        ).all()
        
        if whitelist_entries:
            for entry in whitelist_entries:
                try:
                    network = ipaddress.ip_network(entry.ip_range, strict=False)
                    if client_ip_obj in network:
                        if get_config('log_ip_access', 'true', db) == 'true':
                            print(f"IP {client_ip} 被白名单允许: {entry.ip_range}")
                        return True
                except ValueError:
                    continue
            
            # 如果有白名单但IP不在任何白名单中，则拒绝
            if get_config('log_ip_access', 'true', db) == 'true':
                print(f"IP {client_ip} 不在任何白名单中，拒绝访问")
            return False
        
        # 如果没有白名单，使用默认策略
        return default_policy == 'allow'
        
    except ValueError:
        # IP地址格式错误，使用默认策略
        return get_config('default_access_policy', 'allow', db) == 'allow'


def is_ip_allowed(client_ip: str, db: Session = None) -> bool:
    """检查IP是否被允许访问"""
    if db is None:
        try:
            db_gen = get_db() # 单独再访问，需要自己管理
            db = next(db_gen)
            # 执行查询
            result = _is_ip_allowed_logic(client_ip, db)
            return result
        except:
            pass
        finally:
            try:
                next(db_gen)  # for db.close()
            except StopIteration:
                pass
    else:
        result = _is_ip_allowed_logic(client_ip, db)
        return result


async def ip_access_control(
    request: Request,
    db: Session = Depends(get_db) # db 直接是第一个 yield
):
    """IP访问控制依赖项"""
    client_ip = get_client_ip(request)
    
    if not is_ip_allowed(client_ip, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="访问被拒绝"
        )
    
    return client_ip


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """创建JWT访问令牌"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc)  + expires_delta
    else:
        expire = datetime.now(timezone.utc)  + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_access_token(token: str):
    """验证JWT访问令牌"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


async def admin_auth(admin_token: Optional[str] = Cookie(None)) -> bool:
    """管理员认证依赖项"""
    if not admin_token:
        return False
    
    # 验证JWT令牌
    payload = verify_access_token(admin_token)
    if not payload:
        return False
    
    # 检查管理员标志
    return payload.get('admin', False)


def get_admin_auth_dependency():
    """返回管理员认证依赖项的工厂函数"""
    async def dependency(admin_token: Optional[str] = Cookie(None)):
        if not admin_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="未登录"
            )
        
        payload = verify_access_token(admin_token)
        if not payload or not payload.get('admin', False):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="未登录"
            )
        
        return True
    
    return dependency


# 创建管理员认证依赖项实例
require_admin = get_admin_auth_dependency()