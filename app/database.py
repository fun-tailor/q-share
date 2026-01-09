from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from .models import Base

# 修改数据库路径
from .paths import DB_PATH

# 使用绝对路径
DATABASE_URL = f"sqlite:///{DB_PATH}"

# 创建数据库引擎
engine = create_engine(
    DATABASE_URL, 
    connect_args={"check_same_thread": False},  # SQLite需要这个参数
    pool_size=20,  # 添加连接池配置
    max_overflow=30,
    pool_recycle=3600
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 声明基类
Base = declarative_base()


# 依赖项：获取数据库会话
def get_db():
    """获取数据库会话的依赖项"""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()  # 发生异常时回滚
        raise
    finally:
        db.close()


def init_db():
    """初始化数据库 - 创建所有表"""
    
    Base.metadata.create_all(bind=engine)