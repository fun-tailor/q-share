# FastAPI IM Share (老默闪传)

基于 FastAPI 的文件分享服务，是原 Flask 版本的现代化重构。

## 主要特性

- ✅ **FastAPI 框架**: 高性能、异步支持、自动API文档
- ✅ **类型安全**: 使用 Pydantic 进行请求/响应验证
- ✅ **依赖注入**: 清晰的代码结构，易于测试
- ✅ **JWT 认证**: 安全的管理员会话管理
- ✅ **IP 访问控制**: 支持白名单/黑名单，CIDR格式
- ✅ **后台任务**: APScheduler 定期清理过期文件
- ✅ **文件管理**: 提取码/删除码，下载次数限制，过期时间
- ✅ **配置管理**: 动态配置，支持Logo上传

## 项目结构

```
fastapi_im_share/
├── app/
│   ├── main.py                 # FastAPI 应用入口
│   ├── database.py             # SQLAlchemy 数据库配置
│   ├── models.py               # 数据库模型
│   ├── schemas.py              # Pydantic 模式
│   ├── config.py               # 配置管理
│   ├── dependencies.py         # 依赖项和认证
│   ├── routes/                 # 路由模块
│   │   ├── upload.py           # 上传接口
│   │   ├── download.py         # 下载接口
│   │   └── admin.py            # 管理接口
│   ├── services/               # 业务服务
│   │   ├── file_service.py     # 文件服务
│   │   ├── ip_service.py       # IP控制服务
│   │   ├── cleanup_service.py  # 清理服务
│   │   └── session_service.py  # 会话服务
│   └── utils/                  # 工具模块
│       └── security.py         # 安全工具
├── templates/                  # HTML 模板
├── static/                     # 静态文件
│   ├── css/
│   ├── js/
│   └── img/
├── uploads/                    # 上传文件目录
├── requirements.txt            # 依赖包
├── run.py                      # 启动脚本
└── README.md                   # 说明文档
```

## 安装

1. 安装依赖：
```bash
pip install -r requirements.txt
```

2. 启动服务：
```bash
python run.py
```

3. 或者使用 uvicorn 直接启动：
```bash
uvicorn app.main:app --host 0.0.0.0 --port 5000 --reload
```

## API 文档

启动后访问：
- Swagger UI: http://localhost:5000/docs
- ReDoc: http://localhost:5000/redoc

## 主要接口

### 文件上传
```
POST /api/upload
Content-Type: multipart/form-data

参数:
- file: 文件
- max_downloads: 最大下载次数 (可选, 默认10)
- expire_hours: 过期时间(小时) (可选, 默认72)
```

### 文件下载
```
GET /api/d/{code}
```

### 文件信息
```
GET /api/file-info/{code}
```

### 管理员登录
```
POST /api/admin/login
Content-Type: application/json

{
  "password": "密码"
}
```

### 管理接口
所有管理接口需要管理员认证（JWT Cookie）：
- `GET/POST /api/admin/config` - 配置管理
- `POST /api/admin/upload-logo` - 上传Logo
- `POST /api/admin/cleanup` - 手动清理
- `POST /api/admin/reset` - 系统重置
- `GET /api/admin/stats` - 统计信息
- `GET/POST /api/admin/ip-access` - IP访问控制
- `GET /api/admin/ip-access-data` - IP规则数据
- `GET /api/admin/current-ip` - 当前IP信息

## 配置

默认配置在 `app/config.py` 中定义，可通过管理接口动态修改：

- `site_title`: 站点标题
- `site_subtitle`: 站点副标题
- `logo_url`: Logo地址
- `max_upload_size`: 最大上传大小(MB)
- `allowed_extensions`: 允许的文件扩展名
- `max_downloads`: 默认最大下载次数
- `max_expire_hours`: 默认过期时间
- `admin_password`: 管理员密码
- `ip_access_enabled`: 是否启用IP控制
- `default_access_policy`: 默认访问策略
- `log_ip_access`: 是否记录IP访问

## 数据库

使用 SQLite，数据库文件为 `files.db`，包含以下表：
- `files` - 文件记录
- `site_config` - 站点配置
- `ip_access_control` - IP访问控制规则

## 后台任务

- **定期清理**: 每5分钟检查并删除过期或达到下载限制的文件
- **启动清理**: 检查并清理孤立的文件和数据库记录

## 安全特性

- JWT 令牌认证
- IP 访问控制（白名单/黑名单）
- 文件大小和类型验证
- 路径遍历防护
- CSRF 保护（可通过中间件添加）

## 与 Flask 版本的区别

1. **框架**: Flask → FastAPI
2. **认证**: Session → JWT
3. **并发**: 同步 → 异步
4. **文档**: 手动 → 自动 (Swagger/ReDoc)
5. **依赖**: 装饰器 → Depends()
6. **后台任务**: Threading → APScheduler
7. **验证**: 手动 → Pydantic

## 生产环境部署

1. **关闭调试模式**:
   ```python
   # run.py 中
   uvicorn.run(..., reload=False)
   ```

2. **使用生产服务器**:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 5000 --workers 4
   ```

3. **配置 HTTPS**:
   - 使用 Nginx/HAProxy 反向代理
   - 配置 SSL 证书

4. **环境变量**:
   - 可以使用 `.env` 文件配置敏感信息

## 开发说明

- 代码遵循 FastAPI 最佳实践
- 使用类型注解提高代码可读性
- 服务层与路由层分离
- 所有接口都有完整的错误处理

## 许可证

MIT License