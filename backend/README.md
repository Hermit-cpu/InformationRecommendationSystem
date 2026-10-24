# infosys 后端

英文资讯推荐阅读系统的业务接口与后台任务，FastAPI + SQLAlchemy 2 + PostgreSQL。
数据库按用户要求统一使用 Docker 运行（根目录 `docker-compose.yml`），未来部署同样走 Docker Compose。

## 目录

```
app/
  api/        路由、依赖、序列化、错误(Problem)与游标
  core/       安全、会话、防伪、幂等、主题目录
  models/     SQLAlchemy 模型（schema: app）
  ingest/     RSS/Atom 抓取、解析、规范化、入库
  feedgen/    world 要闻与个人基线快照生成
  jobs/       持久任务引擎（领取/租约/重试）与 worker
alembic/      版本化迁移
tests/        pytest 套件（独立测试库 infosys_test）
```

## 本地启动

前置：Docker Desktop 已运行。

```bash
# 1. 启动数据库（首次会创建卷）
docker compose up -d db

# 2. 创建虚拟环境并安装依赖（Python 3.12）
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"

# 3. 复制环境示例并按需修改
copy .env.example .env

# 4. 执行迁移并初始化管理员（口令仅本次显示在终端，首次登录强制修改）
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.cli init-admin --username admin --password <临时口令>

# 5. 启动 API（开发；如需便捷可设 INFOSYS_DEV_INLINE_WORKER=true 内嵌 worker）
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 6. 生产/正式运行请单独启动 worker 进程
.venv/Scripts/python -m app.jobs.worker
```

前端（frontend/）开发服务器把 `/api` 代理到 `http://127.0.0.1:8000`，
默认数据模式已是真实后端（`VITE_DATA_MODE` 缺省 http）。

## 测试

```bash
.venv/Scripts/python -m pytest
```

测试使用同一容器中的独立数据库 `infosys_test`（每个测试后清空业务表），
不触碰开发库 `infosys`。

## 诚实边界（阶段4）

- 推荐为规则基线（兴趣匹配+时间序），训练算法在阶段5接入；
- AI 域（模型配置、解读、追问）返回明确的未实现/未配置状态，无任何模拟成功；
- 实验数据集与实验运行为诚实空列表，等待实验阶段；
- 图片按来源许可重定向原始地址加载，尚未缓存。
