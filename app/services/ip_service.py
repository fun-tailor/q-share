import ipaddress
from typing import List, Optional
from sqlalchemy.orm import Session
from datetime import datetime

from ..models import IPAccessControl
from ..config import get_config, set_config


def validate_ip_range(ip_range: str) -> bool:
    """验证IP范围格式"""
    try:
        ipaddress.ip_network(ip_range, strict=False)
        return True
    except ValueError:
        return False


def get_ip_rules(db: Session) -> List[IPAccessControl]:
    """获取所有IP访问控制规则"""
    return db.query(IPAccessControl).order_by(IPAccessControl.created_at.desc()).all()


def add_ip_rule(
    ip_range: str, 
    access_type: str, 
    description: str, 
    db: Session
) -> tuple:
    """添加IP访问控制规则"""
    # 验证IP范围格式
    if not validate_ip_range(ip_range):
        return False, "无效的IP范围格式"
    
    # 验证访问类型
    if access_type not in ['whitelist', 'blacklist']:
        return False, "访问类型必须是whitelist或blacklist"
    
    # 检查是否已存在
    existing = db.query(IPAccessControl).filter(
        IPAccessControl.ip_range == ip_range,
        IPAccessControl.access_type == access_type
    ).first()
    
    if existing:
        return False, "该IP范围已存在"
    
    # 获取IP地址（网络地址）
    try:
        network = ipaddress.ip_network(ip_range, strict=False)
        ip_address = str(network.network_address)
    except ValueError:
        return False, "无效的IP范围格式"
    
    # 创建新规则
    try:
        new_rule = IPAccessControl(
            ip_address=ip_address,
            ip_range=ip_range,
            access_type=access_type,
            description=description
        )
        
        db.add(new_rule)
        db.commit()
        db.refresh(new_rule)
        return True, "IP访问控制规则添加成功"
    except Exception as e:
        db.rollback()
        return False, f"添加规则失败: {str(e)}"


def delete_ip_rule(rule_id: int, db: Session) -> tuple:
    """删除IP访问控制规则"""
    rule = db.query(IPAccessControl).filter(IPAccessControl.id == rule_id).first()
    
    if not rule:
        return False, "规则不存在"
    
    try:
        db.delete(rule)
        db.commit()
        return True, "IP访问控制规则删除成功"
    except Exception as e:
        db.rollback()
        return False, f"删除规则失败: {str(e)}"


def toggle_ip_rule(rule_id: int, db: Session) -> tuple:
    """启用/禁用IP访问控制规则"""
    rule = db.query(IPAccessControl).filter(IPAccessControl.id == rule_id).first()
    
    if not rule:
        return False, "规则不存在"
    
    try:
        rule.is_active = not rule.is_active
        db.commit()
        
        status = '启用' if rule.is_active else '禁用'
        return True, f"规则已{status}"
    except Exception as e:
        db.rollback()
        return False, f"切换规则状态失败: {str(e)}"


def update_ip_config(enabled: bool, default_policy: str, log_access: bool, db: Session) -> tuple:
    """更新IP访问控制配置"""
    # 验证默认策略
    if default_policy not in ['allow', 'deny']:
        return False, "默认策略必须是allow或deny"
    
    try:
        set_config('ip_access_enabled', str(enabled).lower(), db)
        set_config('default_access_policy', default_policy, db)
        set_config('log_ip_access', str(log_access).lower(), db)
        return True, "配置更新成功"
    except Exception as e:
        return False, f"配置更新失败: {str(e)}"


def get_ip_config(db: Session) -> dict:
    """获取IP访问控制配置"""
    return {
        'enabled': get_config('ip_access_enabled', 'false', db) == 'true',
        'default_policy': get_config('default_access_policy', 'allow', db),
        'log_access': get_config('log_ip_access', 'true', db) == 'true'
    }


