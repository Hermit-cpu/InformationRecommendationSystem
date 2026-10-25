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

## 来源与采集

内置来源清单由 `python -m app.cli seed-sources` 同步（可重复执行）：

- AI 官方一手：OpenAI News、Google DeepMind、Google AI Blog、Microsoft Research
- AI 第三方镜像：Anthropic News（rsshub.bestblogs.dev，非官方源，界面按名称标注）
- AI 媒体：TechCrunch AI、The Verge AI、MIT Technology Review
- 政治：BBC Politics
- 经济：BBC Business、CNBC Economy、The Economist Finance & Economics
- 美国综合：NPR Top Stories、NPR World、PBS NewsHour World
- 中国：BBC China、SCMP China、CGTN China
- 国际：BBC World

来源带有默认主题、cron 采集周期和 `rights_policy`。worker 每分钟检查到期来源并创建持久采集任务；
也可 `python -m app.cli enqueue-ingests` 手动排队。来源 URL 会做协议、DNS 目标、重定向和流式体积检查，
默认拒绝环回/私网/云元数据地址（本地测试可用 `INFOSYS_ALLOW_PRIVATE_FETCH=true`）。

## 全文与翻译

- 全文：只对 `full_text_allowed` 来源抓取，使用 trafilatura 提取并保存为 `full` 内容版本；失败回退摘要。
- 翻译：可在管理端“翻译设置”配置 OpenAI 兼容服务地址、模型和 API Key；密钥加密存储、只写不读。
  启用后对新/更新文章翻译标题+摘要，结果标注“机器翻译”，保留英文原文；中文只展示，不进入英文检索。
  未配置或关闭时不发起外呼、不伪造译文。也可用环境变量
  `INFOSYS_TRANSLATION_BASE_URL/API_KEY/MODEL` 作为无数据库配置时的开发回退。
  配置后可执行 `python -m app.cli enqueue-translations --limit 50` 回填已有版本；
  `python -m app.cli enqueue-fulltext` 只对 `full_text_allowed` 来源排队。

## 测试与联调

```bash
.venv/Scripts/python -m pytest
```

测试使用同一容器中的独立数据库 `infosys_test`（每个测试后清空业务表），
不触碰开发库 `infosys`。

真实前端联调：

```bash
bash scripts/e2e-real.sh
```

脚本会启动真实 FastAPI（内嵌 worker）、真实 PostgreSQL 和 Vite，用临时 `e2e-reader`
账号跑一条登录→信息流→文章页冒烟测试。

## 备份恢复

```bash
bash scripts/backup-db.sh
bash scripts/restore-db.sh backups/<file>.dump infosys_restore_check
```

备份使用 `pg_dump -Fc`；恢复脚本只写临时库，不覆盖开发库。官方 MIND 数据准备见
`scripts/prepare-mind.py`，不会下载或改写数据集。

## 诚实边界（阶段4）

- 推荐为规则基线（兴趣匹配+时间序），训练算法在阶段5接入；
- AI 域（模型配置、解读、追问）返回明确的未实现/未配置状态，无任何模拟成功；
- 实验数据集与实验运行为诚实空列表，等待实验阶段；
- 图片按来源许可重定向原始地址加载，尚未缓存；
- 当前内置来源均为摘要许可；全文管线就绪但没有真实 `full_text_allowed` 来源；
- MINDsmall 尚未取得，实验工具链已就绪。
