# 阶段4后端基础与真实阅读接入交付记录

日期：2026年10月24日。范围：后端工程、Docker 数据库、账号与会话、持久任务、RSS 采集、真实文章/检索/双信息流、个人数据接入与前端真实模式切换。

## 交付内容

**基础设施**

- `docker-compose.yml`：PostgreSQL 16 容器（`infosys-db`，宿主 127.0.0.1:5433，命名卷持久化），未使用本机 PostgreSQL；后续部署沿用 Docker Compose。
- `backend/`：FastAPI + SQLAlchemy 2 + Alembic + psycopg3（Python 3.12），依赖锁定于 `pyproject.toml`，`.env.example` 提供环境样例。
- 首批迁移 `3ada285ab961`：`app` schema 30 张表（账号、会话、来源、文章/版本/出处/URL键/正文/媒体、采集批次与条目、兴趣、阅读状态、事件、收藏三表、笔记、任务/尝试/幂等、审计、文件、算法配置、运行配置、特征模型、快照/条目、精选、模型配置），含设计要求的组合外键（文章当前版本、版本主出处、快照条目一致性、收藏分组跨表归属）与 GIN 全文索引等关键索引。

**账号与会话（T04.1）**

- `GET /auth/csrf` 预登录会话 + CSRF 令牌；登录成功轮换会话令牌并返回新防伪令牌；数据库只保存 CSRF 摘要。
- 写请求统一校验 Origin 与 `X-CSRF-Token`；登录失败不区分用户存在与否；失败次数按“账号+来源 IP”持久限流，换 cookie 不能重置窗口。
- 首个管理员由 `python -m app.cli init-admin` 创建，临时密码首登强制修改；改密/停用/重置密码撤销全部旧会话；最后一个可用管理员不可停用或降级。
- 管理端账号增改、密码重置由管理员设置新临时密码，响应与日志不回显密码；审计事件（`app.audit_events`，仅脱敏摘要）覆盖账号、来源、资讯、精选、任务取消/重试。

**持久任务（T04.2）**

- `app.jobs`：短事务 `FOR UPDATE SKIP LOCKED` 领取、租约令牌、attempt 记录、可重试退避、取消、手动重试新建关联任务；幂等键同键同请求复用、同键异请求 409；同键并发用事务级 advisory lock 串行化。
- 租约过期任务可被重新领取；旧租约令牌不能覆盖新结果；采集批次重跑会清理上次条目，避免唯一键冲突（有回归测试）。
- worker 独立入口 `python -m app.jobs.worker`；开发便捷 `INFOSYS_DEV_INLINE_WORKER=true` 内嵌线程（默认关闭，已在配置与 README 标注）。
- 来源 cron 调度由 worker 周期检查，创建持久采集任务；多 worker 用 advisory lock 防止重复排队。

**采集与文章（T04.3/T04.4）**

- RSS/Atom 抓取（httpx，协议/DNS 目标/重定向/超时/流式体积预算）与解析（feedparser）；拒绝私网、环回、链路本地和云元数据目标；URL 规范化 v1 + GUID 双通道去重；同 GUID 元数据变化建新版本，并同步更新出处 URL 与 URL 键；同 URL 跨来源合并出处；六项主结论 + 附加统计入 `ingest_batches/items`。
- 文章/媒体链接只接受 http/https；相对链接按订阅地址补全；管理端外链再做一层协议过滤，避免 `javascript:`/`data:` 进入可点击链接。
- 来源 `rights_policy` 真正生效：`metadata_only`/`unverified` 不存摘要、不展示媒体；`summary_allowed` 存摘要；`full_text_allowed` 才允许全文抓取。全文抓取使用 trafilatura，仅对许可来源、活动文章和原始 URL 执行。
- 单条目失败用保存点隔离，单源失败可重试且不阻断其他来源；采集成功/精选变更自动排队 world 名单任务。
- 文章列表（latest/relevance、主题/来源/类型筛选、绑定筛选条件的签名游标、tsvector+标题回退检索）、详情（版本指定、摘要/全文版本、原文链接）、相似报道诚实返回空（阶段5特征）；负反馈在无搜索词的浏览中隐藏、带搜索词可找回；媒体按登记 ID 重定向原始地址（未缓存，阶段4边界）。
- 撤下文章退出公共列表；无本人收藏/笔记/历史的读者不能凭链接读取详情和媒体；本人仍可看到最小元数据，正文与图片关闭。

**信息流（阶段4规则基线，如实标注）**

- world：有效精选按优先级在前，其余按发布/入库时间；理由 `editorial_selection`/`recency`；快照 24 小时过期，过期 410；多来源时按来源数量动态限制单源条数，避免一个来源占满名单。
- personal：任务创建时冻结兴趣与排除集（已读+负反馈，上限2000），规则评分（时间衰减+主题/关键词匹配），理由 `matched_topic`/`matched_keyword`/`recency`；`input_manifest` 记录 honest_note「未使用训练模型与探索编排」；快照内翻页只隐藏负反馈/撤下项、不重排，游标停在最后一条已返回记录，不跳号。
- world 游标只接受 world 快照，个人游标不能跨接口读取；游标包含快照 ID、最后 rank 和到期时间。
- 算法配置/运行配置接口真实可切换；初始化建立 `rule_based` 基线配置。

**个人数据（T05.1 提前并入本轮）**

- 兴趣（ETag/校验/去重）、阅读事件（`client_event_id` 幂等、重发不重复）、标未读保留历史、负反馈设定/撤销、收藏一份+多组整体替换、分组删除保留收藏与笔记、笔记单篇单份（If-None-Match 创建/If-Match 更新/412 冲突/删除空壳/显式重建）、历史与反馈列表。收藏新增/取消/改组与兴趣、阅读、负反馈同步递增 `preference_revision`。
- 全部私有对象服务端校验归属；跨账号访问返回 404 不泄露存在性（有测试覆盖）。

**AI 域（诚实未接入）**

- `/model-protocols` 返回空（未实现协议不列出）；模型配置读 404、写/校验 501 `AI_NOT_IMPLEMENTED`；发起解读在未配置时 409 `MODEL_CONFIG_REQUIRED`；解读/对话列表为真实空。阶段6接入真实调用。
- 新增可选的标题+摘要机器翻译：管理端“翻译设置”可配置 OpenAI 兼容 Base URL、模型和 API Key；密钥加密存储、只写不读，更换地址必须重新提供密钥。结果标注“机器翻译”，保留英文原文；中文只展示，不进入英文检索。未配置或关闭时不发起任何外部请求；环境变量仅作开发回退。
- 全文抓取只对 `full_text_allowed` 来源入队；当前内置来源均为 `summary_allowed`，因此不会默认镜像全文。

**前端接入**

- HTTP 客户端补 CSRF：写请求前 `GET /auth/csrf` 预检、登录轮换更新令牌、`CSRF_INVALID` 自动重取重试一次、401 清理令牌；登录被拒不触发会话过期事件。
- 默认数据模式改为 `http`（`services/index.ts`）；Vite 开发代理 `/api` → `127.0.0.1:8000`；单测（`.env.test`）与 e2e（`.env.demo` + playwright `--mode demo`）显式锁定模拟层。
- 首页新增“生成我的推荐”入口（真实模式新用户无快照时）；登录页、页头/页尾、我的页和管理端外壳按数据模式区分；实验与 AI 页面仍明确标注“未接入/示例”，不伪造真实能力；管理契约 `simulated` 放宽为 boolean，真实后端返回 `false`。
- 模拟层标注清理边界（见下）。

## 验证结果

- 后端 pytest：56 项通过（独立测试库 `infosys_test`，docker 容器内，逐测试清表）。新增覆盖：翻页边界不跳号、world 游标拒绝个人快照、撤下详情/媒体关闭、采集同任务重跑、账号+IP 登录限流、CSRF 摘要、游标筛选绑定、私网目标拒绝、许可来源全文、翻译未配置不伪造、租约过期重领与旧 worker 拒绝、cron 调度。
- 前端：`pnpm lint`、`format:check`、`typecheck`、`test:unit`（123 项）、`build`、mock `test:e2e`（26 项）全部通过。
- 真实端到端（本机，非模拟）：19 个 RSS/Atom 来源入库 687 篇（含 OpenAI News、Google DeepMind、Google AI Blog、Microsoft Research 官方一手源，以及 Anthropic News 第三方镜像）；主题分布为 technology 239、world 234、business 165、politics 48、culture 1；world 快照 60 篇、19 个来源均覆盖；真实后端 Playwright 冒烟（登录→首页→主报道→文章页）通过。
- 备份恢复：`scripts/backup-db.sh` 生成 687 篇/19 来源的 dump，`scripts/restore-db.sh` 恢复到临时库并核对数量后删除。
- 服务重启/租约：旧会话与数据保持；租约过期重领和旧 worker 拒写有自动测试；采集批次重跑不再撞唯一键。

## 模拟数据清理边界（按“接入一批清理一批”约定）

- 正式应用默认 `VITE_DATA_MODE=http`，代码路径上不再加载 `services/mock/*`；真实请求失败不会回退模拟成功。
- 模拟层保留为显式测试夹具：单测 `.env.test`、e2e `.env.demo` 显式启用；文件头已标注“禁止真实模式使用，阶段6删除”。
- 阶段6完成 AI 真实接入并将 e2e 迁移到真实后端后，整体删除 `services/mock/` 及 `.env.demo`/`.env.test` 的 mock 锁定。
- 首页“推荐理由为模拟示例”等文案已改为按数据模式区分；管理端 `simulated` 字段真实模式返回 `false`。

## 仍未实现（不因本轮完成而消失）

- T04.6 已完成：MINDsmall train/dev 已就位，生成散列、质量报告与 45,000/5,000 用户内部划分；官方 dev 保留，原始数据不进入业务库。见[数据准备记录](mindsmall-preparation.md)。
- 机器翻译需要用户提供 OpenAI 兼容的 Base URL、密钥和模型；未配置时保持英文且不发外呼。
- 当前内置来源均为 `summary_allowed`；全文管线已实现，但没有真实来源被标记为 `full_text_allowed`，因此没有实际全文入库。
- 图片缓存与逐来源媒体权限细化、相似报道/同事件聚类（阶段5）、训练算法与探索编排（阶段5）、AI 真实调用与到期清理（阶段6）、完整实验（阶段7）、部署制度（阶段8）。
- 会话/任务参数（TTL、租约时长、限流阈值）为工程默认值，未经安全核定。

## 本地账号（开发库）

- 本地账号由 `python -m app.cli init-admin` 或 `create-local-user` 创建；口令不写入文档、不提交仓库。
- 真实 E2E 使用 `scripts/e2e-real.sh` 临时创建 `e2e-reader`，仅用于本地联调。
