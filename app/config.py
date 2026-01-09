from typing import Optional
from datetime import datetime
from .database import get_db
from .models import SiteConfig
from sqlalchemy.orm import Session

from .paths import UPLOADS_PATH  #路径

# 默认配置
DEFAULT_CONFIGS = {
    'site_title': '快传',
    'site_subtitle': 'simple,fast,elegant - file service',
    'logo_url': '/static/img/logo.png',
    'max_upload_size': '2000',  # MB
    'allowed_extensions': 'jpg,jpeg,png,gif,pdf,doc,docx,xls,xlsx,ppt,pptx,txt,zip,rar,mp4,mp3,md,html',
    'max_downloads': '10',
    'max_expire_hours': '72',
    'footer_text': 'carful about sensitive infomation',
    'header_text': '简单，方便，优雅 - 文件分享',
    'admin_password': 'admin123',  # 默认密码，首次登录后应修改
    'upload_folder': UPLOADS_PATH,  # 使用绝对路径
    'ip_access_enabled': 'false',  # 是否启用IP访问控制
    'default_access_policy': 'allow',  # 默认策略：allow 或 deny
    'log_ip_access': 'true',  # 是否记录IP访问日志
}


def get_config(key: str, default: Optional[str] = None, db: Session = None) -> Optional[str]:
    """获取配置值, 访问 db"""
    if db is None:
        # 如果没有提供db，尝试获取一个临时会话
        try:
            db = next(get_db())
        except:
            pass
    
    if db:
        config = db.query(SiteConfig).filter(SiteConfig.key == key).first()
        if config:
            return config.value
    
    # 返回默认值
    if key in DEFAULT_CONFIGS:
        return DEFAULT_CONFIGS[key]
    
    return default


def set_config(key: str, value: str, db: Session = None) -> bool:
    """设置配置值"""
    if db is None:
        # 如果没有提供db，尝试获取一个临时会话
        try:
            db = next(get_db())
        except:
            return False
    
    try:
        config = db.query(SiteConfig).filter(SiteConfig.key == key).first()
        if config:
            config.value = value
            config.updated_at = datetime.now()
        else:
            config = SiteConfig(key=key, value=value)
            db.add(config)
        
        db.commit()
        return True
    except Exception as e:
        print(f"设置配置失败: {e}")
        if db:
            db.rollback()
        return False


def init_default_configs(db: Session = None) -> None:
    """初始化默认配置"""
    if db is None:
        try:
            db = next(get_db())
        except:
            return
    
    try:
        for key, value in DEFAULT_CONFIGS.items():
            if not db.query(SiteConfig).filter(SiteConfig.key == key).first():
                config = SiteConfig(key=key, value=value)
                db.add(config)
        db.commit()
    except Exception as e:
        print(f"初始化默认配置失败: {e}")
        if db:
            db.rollback()


def get_all_configs(db: Session = None) -> dict:
    """获取所有配置，从脚本默认读取"""
    configs = {}
    for key in DEFAULT_CONFIGS.keys():
        configs[key] = get_config(key, db=db)
    return configs


def update_configs(config_data: dict, db: Session = None) -> bool:
    """批量更新配置"""
    if db is None:
        try:
            db = next(get_db())
        except:
            return False
    
    try:
        for key, value in config_data.items():
            if key in DEFAULT_CONFIGS:
                set_config(key, value, db)
        return True
    except Exception as e:
        print(f"批量更新配置失败: {e}")
        return False