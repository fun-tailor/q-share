from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class File(Base):
    """文件模型 - 存储上传文件的元数据"""
    __tablename__ = 'files'
    
    id = Column(Integer, primary_key=True)
    original_filename = Column(String(255), nullable=False)
    filename_on_disk = Column(String(255), nullable=False)
    extract_code = Column(String(6), unique=True, nullable=False)
    delete_code = Column(String(16), unique=True, nullable=False)
    upload_time = Column(DateTime, nullable=False, default=datetime.now)
    expires_at = Column(DateTime, nullable=False)
    max_downloads = Column(Integer, nullable=False, default=1)
    current_downloads = Column(Integer, nullable=False, default=0)
    note = Column(String(20), nullable=True)  # 备注信息，最多20字
    share_to_square = Column(Boolean, nullable=False, default=False)  # 是否分享到文件广场
    file_size = Column(Integer, nullable=False, default=0)  # 文件大小（字节）
    created_at = Column(DateTime, nullable=False, default=datetime.now)  # 创建时间


class SiteConfig(Base):
    """站点配置模型 - 键值对配置存储"""
    __tablename__ = 'site_config'
    
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class IPAccessControl(Base):
    """IP访问控制模型 - 白名单/黑名单管理"""
    __tablename__ = 'ip_access_control'
    
    id = Column(Integer, primary_key=True)
    ip_address = Column(String(45), nullable=False)  # 支持IPv6
    ip_range = Column(String(45), nullable=False)    # CIDR格式
    access_type = Column(String(10), nullable=False)  # 'whitelist' 或 'blacklist'
    description = Column(String(255))  # 描述
    created_at = Column(DateTime, default=datetime.now)
    is_active = Column(Boolean, default=True)
    
    __table_args__ = (UniqueConstraint('ip_range', 'access_type'),)