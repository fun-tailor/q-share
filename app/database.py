from contextlib import contextmanager
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base

# 修改数据库路径
from .paths import DB_PATH

# 使用绝对路径
DATABASE_URL = f"sqlite:///{DB_PATH}"



# 创建数据库引擎
engine = create_engine(
    DATABASE_URL, 
    connect_args={"check_same_thread": False},  # SQLite多线程支持
    pool_size=20,               # 添加连接池配置
    max_overflow=30,            # 最大溢出连接数
    pool_recycle=3600           # 连接回收时间(秒)
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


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
    Base.metadata.create_all(bind=engine) #检查表存在，创建缺失的


# db 管理（edge case）
def acquire_db_if_needed(db:Session=None):
    """
    如果db为None则获取新的数据库会话，返回(db, should_close)元组
    should_close表示是否需要在使用后关闭该会话
    """
    if db is None:
        try:
            db = next(get_db())
            return db, True  # 需要关闭
        except Exception as e:
            raise RuntimeError(f"无法获取数据库会话: {e}")
    else:
        return db, False  # 不需要关闭

def release_db_if_acquired(db:Session, should_close:bool):
    """
    根据should_close标志决定是否关闭数据库会话
    """
    if should_close and db is not None:
        try:
            db.close()
        except:
            pass  # 忽略关闭时的异常

# db 管理上下文
@contextmanager
def auto_close_db(db: Optional[object] = None):
    """
    自动管理数据库会话的上下文管理器
    如果传入的db为None，则自动获取新的会话并在退出时关闭
    如果传入了现有的db，则直接使用，不负责关闭
    """
    temp_db = False
    original_db = db
    
    if db is None:
        # 没有提供db时，获取临时会话
        try:
            db = next(get_db())
            temp_db = True  # 标记这是临时获取的db，需要关闭
        except Exception as e:
            raise RuntimeError(f"无法获取数据库会话: {e}")
    
    try:
        yield db
    finally:
        # 只在需要时（临时获取的db）才关闭
        if temp_db and db is not None:
            try:
                db.close()
            except:
                pass  # 忽略关闭时的异常