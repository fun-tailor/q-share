from fastapi import FastAPI, Request, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager # fastapi lifespan

from typing import Optional
import os
import threading
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
import logging
from datetime import datetime, timedelta

from .database import init_db, get_db
from .config import init_default_configs, get_config
from .services.cleanup_service import cleanup_expired_and_limit_reached_files, startup_cleanup
from .dependencies import ip_access_control, verify_access_token
from .services.session_service import create_admin_token, validate_admin_password

# 导入路由
from .routes.upload import router as upload_router
from .routes.download import router as download_router
from .routes.admin import router as admin_router
from .routes.api import router as api_router

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

#间隔清理时间
CLEAN_INTERVAL = 10

@asynccontextmanager
async def lifespan(app: FastAPI):
    """取代 @app.on_event 的新 FastAPI 写法, yield 代表主程序运行 """
    startup_event(app=app)
    yield
    shutdown_event()

# 创建FastAPI应用
app = FastAPI(
    title="快传",
    description="IM\'Share - 简单快速，安全可靠的文件传输服务",
    version="0.1.0",
    lifespan=lifespan
)


# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 配置Jinja2模板
templates = Jinja2Templates(directory="templates")

# 挂载静态文件目录
app.mount("/static", StaticFiles(directory="static"), name="static")

# 注册路由 - 注意顺序：admin_router 包含所有 admin 相关路由
app.include_router(upload_router)
app.include_router(download_router)
app.include_router(admin_router)
app.include_router(api_router)


@app.get("/", dependencies=[Depends(ip_access_control)])
async def home(request: Request, db: Session = Depends(get_db)):
    """首页 - 使用Jinja2模板渲染"""
    try:
        # 获取配置数据
        context = {
            "request": request,
            "site_title": get_config('site_title', db=db),
            "site_subtitle": get_config('site_subtitle', db=db),
            "logo_url": get_config('logo_url', db=db),
            "header_text": get_config('header_text', db=db),
            "footer_text": get_config('footer_text', db=db)
        }
        return templates.TemplateResponse("index.html", context)
    except Exception as e:
        logger.error(f"渲染首页时出错: {e}")
        # 如果模板渲染失败，返回简单的HTML响应
        return HTMLResponse("""
        <html>
            <head><title>快传</title></head>
            <body style="font-family: Arial, sans-serif; text-align: center; padding: 50px;">
                <h1>快传</h1>
                <p>IM'Share - 简单快速，安全可靠的文件传输服务</p>
                <p>模板加载失败，请检查模板文件</p>
                <p>API文档: <a href="/docs">/docs</a></p>
            </body>
        </html>
        """)


def startup_event(app:FastAPI):
    """应用启动时的初始化"""
    logger.info("应用启动中...")
    
    # 确保必要的目录存在
    upload_folder = 'uploads'
    static_folders = ['static', 'static/css', 'static/js', 'static/img']
    
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    
    for folder in static_folders:
        if not os.path.exists(folder):
            os.makedirs(folder)
    
    # 初始化数据库
    init_db()
    
    # 初始化默认配置
    try:
        db = next(get_db())
        init_default_configs(db)
        
        # 执行启动清理
        startup_cleanup(db)
        db.close()
    except Exception as e:
        logger.error(f"初始化时出错: {e}")
    
    # 启动后台清理任务（使用APScheduler）
    try:
        scheduler = BackgroundScheduler()
        
        def cleanup_job():
            try:
                db = next(get_db())
                count, files = cleanup_expired_and_limit_reached_files(db)
                if count > 0:
                    logger.info(f"后台清理完成，删除了 {count} 个文件")
                db.close()
            except Exception as e:
                logger.error(f"后台清理任务出错: {e}")
        
        # 每10分钟执行一次清理
        scheduler.add_job(
            cleanup_job,
            trigger=IntervalTrigger(minutes=CLEAN_INTERVAL),
            id='cleanup_job',
            replace_existing=True
        )
        
        scheduler.start()
        logger.info(f"后台清理任务已启动，每{CLEAN_INTERVAL}分钟执行一次")
        
        # 保存调度器实例到应用状态
        app.state.scheduler = scheduler
        
    except Exception as e:
        logger.error(f"启动后台任务时出错: {e}")
    
    logger.info("应用启动完成")


async def shutdown_event(app:FastAPI):
    """应用关闭时的清理"""
    logger.info("应用关闭中...")
    
    # 停止调度器
    if hasattr(app.state, 'scheduler'):
        try:
            app.state.scheduler.shutdown()
            logger.info("后台任务已停止")
        except Exception as e:
            logger.error(f"停止后台任务时出错: {e}")
    
    logger.info("应用已关闭")


@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {"status": "healthy", "service": "快传"}


# 错误处理
@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return HTMLResponse(
        content=f"""
        <html>
            <head><title>404 - 页面未找到</title></head>
            <body style="font-family: Arial, sans-serif; text-align: center; padding: 50px;">
                <h1>404 - 页面未找到</h1>
                <p>请求的路径: {request.url.path}</p>
                <p><a href="/">返回首页</a></p>
            </body>
        </html>
        """,
        status_code=404
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    return HTMLResponse(
        content="""
        <html>
            <head><title>500 - 服务器错误</title></head>
            <body style="font-family: Arial, sans-serif; text-align: center; padding: 50px;">
                <h1>500 - 服务器错误</h1>
                <p>抱歉，服务器遇到了一些问题</p>
                <p><a href="/">返回首页</a></p>
            </body>
        </html>
        """,
        status_code=500
    )