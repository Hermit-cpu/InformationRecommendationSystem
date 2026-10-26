# 英文资讯推荐阅读系统

InformationRecommendationSystem 是面向个人和小范围使用的资讯阅读系统，也是用于推荐算法学习与实验的实训项目。

系统从 RSS/Atom 订阅源定时收集英文资讯，提供分类浏览、个性化推荐、收藏、笔记和 AI 中文解读。RSS/Atom 可以理解为新闻网站提供的更新清单；系统按照来源许可展示摘要或全文，并保留原文入口。

## 主要功能

| 模块 | 功能 |
| --- | --- |
| 资讯阅读 | 信息流、主题筛选、关键词搜索、文章详情和相似报道 |
| 个性化推荐 | 根据兴趣、阅读和收藏等信号推荐资讯，支持规则、内容与加权混合算法 |
| 个人资料库 | 多组收藏、文章笔记、阅读历史和“不感兴趣”反馈 |
| AI 辅助阅读 | 配置个人模型服务，对当前文章生成中文解读、英文引用并连续追问 |
| 翻译 | 管理员配置模型服务后，翻译文章标题和摘要，保留英文原文 |
| 后台管理 | 账号、来源、采集任务、文章、推荐策略和实验结果管理 |
| 离线实验 | 使用 MINDsmall 对比热度、内容和混合推荐方法 |

内容推荐采用 TF-IDF：根据词语在文章中和整个文章集合中的出现情况衡量重要性，再比较文章与用户兴趣的相似程度。它不需要在服务器上运行大语言模型。

AI 功能需要用户提供可用的 OpenAI 兼容 Chat Completions 服务地址、模型名和 API Key；标题与摘要翻译由管理员单独配置。未配置时不会产生真实模型结果。AI 服务可能另行收费。

## 技术与目录

- **前端**：Vue 3、TypeScript、Vite、Pinia、Vue Router。
- **后端**：Python、FastAPI、SQLAlchemy、Alembic。
- **数据库**：PostgreSQL 16，通过 Docker Compose 在本地运行。
- **后台任务**：独立 Python 进程，负责采集、翻译、推荐快照和 AI 请求等任务。
- **验证工具**：ESLint、Vitest、Playwright、pytest。

```text
InformationRecommendationSystem/
├── frontend/          网页界面、接口适配与前端测试
├── backend/           业务接口、数据库迁移、后台任务与后端测试
├── docs/
│   ├── requirements/  实训约束与需求验收
│   ├── design/        功能、接口、数据库与推荐设计
│   ├── development/   开发计划、交付与联调记录
│   ├── api/           OpenAPI 接口说明
│   └── datasets/      本地离线数据集说明
├── experiments/       推荐算法实验脚本与结果
├── scripts/           备份、恢复、联调与数据准备脚本
└── docker-compose.yml 本地 PostgreSQL 配置
```

## 本地启动

下面使用 Windows PowerShell。需要准备 Git、Python 3.12、Node.js 24、pnpm 11.21.0，以及已启动的 Docker Desktop。前端包管理器版本以 [frontend/package.json](frontend/package.json) 为准。

当前 Docker Compose **只启动数据库**，前端、后端接口和后台任务分别运行。

### 1. 获取代码并启动数据库

```powershell
git clone https://github.com/Hermit-cpu/InformationRecommendationSystem.git
cd InformationRecommendationSystem
docker compose up -d db
docker compose ps
```

等待数据库状态为 `healthy` 后继续。数据库默认只监听本机 `127.0.0.1:5433`，数据保存在 Docker 卷 `pgdata` 中。

### 2. 安装后端并初始化

在仓库根目录执行：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

编辑 `backend/.env`。本地数据库连接与 Compose 默认配置配套；会话密钥、游标签名密钥和 `INFOSYS_DATA_ENCRYPTION_KEY` 请替换为各自独立的随机长字符串，真实密钥不要提交到 Git。

执行迁移、创建管理员和导入资讯来源。将 `YOUR_TEMP_PASSWORD` 替换为自行设置的临时密码，首次登录后需要修改：

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.cli init-admin --username admin --password "YOUR_TEMP_PASSWORD"
.\.venv\Scripts\python.exe -m app.cli seed-sources
.\.venv\Scripts\python.exe -m app.cli enqueue-ingests
```

上述操作创建数据库结构、账号、来源和待执行任务，不会把其他人的文章库、收藏或模型密钥下载到本机。

### 3. 启动后端接口

在 `backend` 目录运行，并保持终端打开：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

健康检查地址：<http://127.0.0.1:8000/api/v1/health>。

### 4. 启动后台任务

另开一个终端，进入 `backend` 目录：

```powershell
.\.venv\Scripts\python.exe -m app.jobs.worker
```

这个进程会持续检查和执行任务。只启动接口、不启动后台任务时，采集、翻译和 AI 请求等任务无法正常完成。

### 5. 启动前端

再开一个终端，进入 `frontend` 目录：

```powershell
pnpm install --frozen-lockfile
pnpm dev
```

打开 <http://127.0.0.1:5173>，使用刚创建的管理员账号登录。默认连接真实后端；首次采集需要等待后台任务完成，初始文章列表可能为空。

前端开发服务器会把 `/api` 请求转发到本机 `8000` 端口。需要其他人使用时，由管理员在管理端创建账号。

Linux/macOS 使用虚拟环境中的 `.venv/bin/python`，并用对应系统命令复制环境配置文件。

## 推荐与 AI 配置

- 新数据库默认使用规则推荐。已有文章后，可在管理端构建并启用特征模型，再创建和启用内容或混合推荐配置；没有特征模型时会明确回退规则推荐。
- 也可以在 `backend` 目录执行 `python -m app.cli build-feature-model --activate`，其中 `python` 应使用项目虚拟环境；此命令只构建并启用特征模型，不会自动切换推荐算法。
- 用户在个人模型配置页面填写服务地址、模型名和密钥，显式校验后再使用文章解读与追问。
- 管理员在“翻译设置”配置标题和摘要翻译。模型密钥在后端加密保存，前端构建变量不能用于保存真实密钥。

仅查看界面时，可在 `frontend` 目录运行 `pnpm dev --mode demo`，使用显式模拟数据。演示账号规则见 [demo-accounts.ts](frontend/src/services/demo-accounts.ts)；模拟结果不能作为真实接口或模型调用的验收证据。

## 测试与构建

前端检查，在 `frontend` 目录执行：

```powershell
pnpm lint
pnpm test:unit
pnpm build
```

`pnpm build` 包含 TypeScript 类型检查，输出目录为 `frontend/dist`。浏览器流程测试使用 `pnpm test:e2e`，首次运行需要先执行 `pnpm exec playwright install chromium`。

后端检查，在 `backend` 目录执行：

```powershell
.\.venv\Scripts\python.exe -m pytest
```

后端测试需要 `infosys-db` 容器运行，会重建独立测试库 `infosys_test` 并清理测试数据，不使用业务库 `infosys`。

真实前后端浏览器联调、数据库备份与恢复说明见 [后端说明](backend/README.md)。相关 Bash 脚本使用 Windows 虚拟环境路径，切换运行系统时需要核对路径。

## 离线实验

MINDsmall 是用于新闻点击推荐研究的数据集。原始数据需要自行从官方入口取得并遵守许可，不随本仓库分发，也不写入业务数据库。

- [数据准备说明](docs/datasets/mindsmall/README.md)
- [首轮实验报告](experiments/mind/first-round-report.md)
- [实验结果 JSON](experiments/mind/first-round-results.json)

当前报告是确定性抽样实验，不是官方全量榜单，也不能证明线上收藏、负反馈或 AI 功能的效果。

## 部署说明与当前边界

完整运行需要网页静态文件、后端接口、PostgreSQL 和持续运行的后台任务。一台 Linux 服务器可以承载这几部分；当前仓库尚未提供整套生产部署的 Compose 配置。

- 前端可以构建后部署到静态托管平台，但还需要连接真实后端。
- Vite 的开发代理不会随构建产物发布，正式环境需要配置 `/api` 请求转发或 `VITE_API_BASE`，并验证 Cookie 和允许访问的来源。
- 正式部署需使用 HTTPS、替换默认数据库密码与应用密钥、启用安全 Cookie，并安排数据库备份。
- 资讯采集和模型调用需要服务器能够访问对应来源与服务，实际可用性取决于网络、来源许可和供应商支持范围。
- 全文抓取仅对明确允许全文的来源执行，当前内置来源以摘要许可为主。
- AI 引用核对只表示引文存在于实际输入材料，不代表已完成事实核查。

## 项目文档

- [首版需求与验收标准](docs/requirements/首版需求与验收标准.md)
- [实训约束与需求对照](docs/requirements/实训约束与需求对照.md)
- [总体技术设计](docs/design/总体技术设计.md)
- [推荐算法与实验设计](docs/design/推荐算法与实验设计.md)
- [OpenAPI 接口说明](docs/api/openapi.json)
- [推荐算法接入记录](docs/development/phase-5-recommendation-delivery.md)
- [AI 解读与追问交付记录](docs/development/phase-6-ai-delivery.md)
- [页面记忆与返回约定](docs/development/page-navigation-memory.md)
