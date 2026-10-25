# API接口设计草案

编写日期：2026年10月23日。状态：与数据库协同设计的接口契约草案，没有实现或启动真实API。

API是前后端约定的“办事窗口”：页面发送什么，服务端返回什么，失败后怎么办。本文与[数据库设计](数据库设计.md)、[前端信息架构](前端信息架构.md)配套，简明说明见[设计导读](接口与数据设计导读.md)。文中JSON、ID和时间均为设计示例，不代表真实新闻、账号或运行结果。

前端字段与模拟适配约定见[前端数据与模拟契约](前端数据与模拟契约.md)；页面状态与错误交互见[前端状态清单](前端页面状态与验收.md)。这些是实现前约定，不代表API已实现。

## 统一约定

| 项目 | 本稿约定 |
| --- | --- |
| 地址 | 统一前缀`/api/v1`；下面表格省略前缀；浏览器与API同站点部署 |
| 身份 | 服务端会话；线上cookie采用Secure、HttpOnly、SameSite及受限路径设置，不能将令牌放进URL；私有路径的用户来自会话 |
| 登录范围 | 除登录、CSRF和身份探测外的业务接口默认要求登录；“公共资讯”表示账号之间可共用内容，不等于新增匿名访客业务；临时密码未更换时只开放必要认证操作 |
| 私有数据 | 用`/me/...`表示“当前登录用户”；请求不接受可用于冒充归属的user_id；管理员接口也不直接查询他人笔记或模型凭据 |
| 数据 | 请求／成功响应通常为`application/json`；错误为`application/problem+json`；ID为UUID，时间为带时区的ISO 8601 |
| 内容渲染 | 摘要、笔记及AI文字作为文本或受控内容块返回，不直接注入未清理HTML；原文、图片和引用链接另行校验协议与权限 |
| 只读 | GET获取数据，不负责标已读、提交推荐计算、运行实验或产生模型调用 |
| 写操作 | POST提交事件／任务，PUT设定完整状态，PATCH修改有限字段，DELETE删除或撤销；字段均按请求模型白名单校验 |
| 页大小 | 建议默认20、最多100，作为可调整接口限制，不是校方要求或性能承诺 |
| 列表 | `items`、`next_cursor`、`has_more`；一般不用不断变化的全库total；管理统计另有带截止时间的接口 |
| 幂等 | 幂等指同一操作因网络重发，不重复办事；创建任务的POST要求Idempotency-Key；键作用域为当前用户＋操作 |
| 并发编辑 | GET返回ETag版本标记；更新笔记、分组、模型配置等带If-Match；新建单例资源带If-None-Match: *；旧版本更新返回412 |
| 敏感缓存 | 含身份、个人状态、笔记、凭据状态及AI内容的响应默认Cache-Control: no-store；公共world名单内部可共享，但叠加个人状态后的HTTP响应不可跨账号缓存 |

GET与写操作分开、PUT的幂等语义及If-Match条件更新参考[HTTP官方语义规范](https://www.rfc-editor.org/rfc/rfc9110.html)。缺少必需版本条件时采用400 PRECONDITION_REQUIRED，条件不匹配用412；本稿没有宣称已经实现并发保护。

同一Idempotency-Key、同一规范请求内容，返回原资源及其当前状态；同键不同内容返回409 IDEMPOTENCY_KEY_REUSED。重试相同AI操作先复用原键；用户明确新生成才使用新键。幂等记录保留期限可配置，建议初始24小时；超出期限不保证重放去重，客户端先查回已有任务。认证失效和账号停用仍需重新检查，不能用旧幂等响应绕过权限。

### 字段边界建议

这些是首版可调整的输入边界，不是限制资讯主题或学校规定：用户名3—64个ASCII字母／数字／点／下划线／连字符，按小写比较；显示名及分组名1—80个字符；英文关键词每项1—100个字符、最多50项；搜索词最多500个字符；笔记正文1—50000个字符；一次分组归属最多50个不同ID；Base URL最多2048字符，禁止账号密码、查询串和片段；模型名1—256字符；密钥禁止换行及静默截断。缺省、空字符串和null的含义逐字段明确。

采集响应、解压后大小、正文长度及模型输入另设可配置预算；超过预算明确拒绝或标记partial，不能把字符数直接当token数。固定路径如`/latest`应在动态ID路由之前注册或明确区分，避免被当作UUID解析。

### 登录防护

1. `GET /auth/csrf`建立短时预登录会话并返回绑定的防伪token。
2. 所有写请求，包括登录、退出和密码修改，验证Origin及`X-CSRF-Token`；登录成功旋转会话令牌，旧预登录令牌失效。
3. 登录cookie不提供给页面脚本读取，CSRF token由同源接口取得。SameSite是额外保护，不是完整替代。
4. 登录错误不区分“用户不存在”与“密码错”；服务端配置限流。跨站CORS默认不开放。

上述设计参考[OWASP CSRF建议](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)。限流阈值、会话有效期和密码散列参数在认证实现前核定。

### 错误结构

```json
{
  "type": "about:blank",
  "title": "当前内容已被另一个页面修改",
  "status": 412,
  "code": "REVISION_CONFLICT",
  "detail": "请重新读取最新内容后再保存。",
  "request_id": "example-request-001",
  "retryable": false
}
```

`code`供页面判断，`detail`面向用户；生产错误不返回SQL、堆栈、真实密钥、内部文件路径或未经脱敏的供应商响应。结构参考[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)，code/request_id/retryable是本系统扩展字段。

| 状态码 | 使用场景 |
| --- | --- |
| 400 | 游标、版本条件或请求组合无效 |
| 401 | 未登录、会话过期 |
| 403 | 当前角色不能管理系统，或CSRF／来源校验失败 |
| 404 | 对象不存在，或私人对象不属于当前用户；不区别泄露他人对象是否存在 |
| 409 | 幂等键冲突、已有相同运行任务、材料／配置版本变化等业务冲突 |
| 410 | 推荐快照已过期，或明确允许公开告知的材料版本已清理 |
| 412 | If-Match不符合当前版本 |
| 422 | 字段、协议、长度或参数组合不符合约束 |
| 429 | 请求或用户任务并发超限，可附Retry-After |
| 503 | 当前没有可用要闻名单等暂时不可用状态 |

异步任务执行失败通常记录在任务结果里，读取任务本身仍返回200；不能因为worker失败就让状态查询一直返回500。

## 登录、账号与公共字典

| 方法 | 路径 | 请求与响应要点 |
| --- | --- | --- |
| GET | `/auth/csrf` | 返回csrf_token及有效期；不返回会话令牌 |
| POST | `/auth/login` | username/password；成功设置新cookie，返回当前账号、角色及must_change_password；不开放注册 |
| GET | `/auth/session` | 当前身份和权限；匿名可返回authenticated=false；不触发业务写入 |
| POST | `/auth/logout` | 撤销当前会话并清cookie；重复退出可视为已完成 |
| PUT | `/me/password` | current_password/new_password；成功后撤销旧会话并要求重新登录；请求体不进日志 |
| GET | `/topics` | 中文主题名、代码、主题词典版本；不提供任意英文语义翻译承诺 |
| GET | `/sources` | 当前可展示的来源名称、ID和语言等；不返回内部采集错误详情或鉴权信息 |

管理用户接口见后文。首次兴趣设置是否允许跳过，仍作为页面细节建议；后端允许兴趣为空并按明确的冷启动策略返回推荐，避免未配AI时无法阅读。

## 发现、详情与图文

| 方法 | 路径 | 请求与响应要点 |
| --- | --- | --- |
| GET | `/articles` | q、topic、source_id、content_kind、sort、cursor、limit；sort只允许latest/relevance；relevance仅在有查询时使用 |
| GET | `/articles/{article_id}` | 可带version_id读取快照指定的元数据版本；返回可显示内容和当前个人状态；不标已读 |
| GET | `/articles/{article_id}/similar` | 返回不同报道的来源、摘要及相似关系说明；不宣称已经完成同事件聚类或事实核查 |
| GET | `/articles/{article_id}/content-versions/{content_id}` | 核对文章、版本、可展示权限和保留期限，只返回允许查看的文本块 |
| GET | `/media/{media_id}` | 按已登记媒体ID返回获准缓存的图片或受控占位；不接受任意远程URL当图片代理 |
| GET | `/artifacts/{artifact_id}/download` | 按文件类型及归属授权下载；私人文件只本人可读，实验／系统文件按管理员权限读取；不返回服务器路径 |

普通列表游标绑定筛选、排序及检索配置版本。最新排序采用明确的时间表达式与ID作为尾键，日期缺失不冒充真实发布时间。列表返回sort_time及sort_time_kind；相关度排序携带检索时刻／配置版本。发现页允许资讯实时变化，不承诺与推荐快照相同的长期冻结；不再支持旧检索配置时返回CURSOR_EXPIRED要求重查。

多来源查询用文章为单位去重，不把一个文章的多个出处变成多条结果。每页只叠加当前用户自己的状态；不提供无需身份即可携带他人状态的响应。

### ArticleCard的主要字段

```json
{
  "article_id": "11111111-1111-4111-8111-111111111111",
  "article_version_id": "22222222-2222-4222-8222-222222222222",
  "title": "Example news title",
  "summary": "A fictional summary used only to explain the interface.",
  "topic": {"code": "technology", "label": "科技"},
  "sources": [{"id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "name": "示例来源"}],
  "published_at": null,
  "date_quality": "missing",
  "first_seen_at": "2026-10-23T09:00:00+08:00",
  "content_kind": "image_article",
  "cover": {
    "media_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
    "url": "/api/v1/media/bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
    "alt": "示例图片说明",
    "credit": "示例作者",
    "availability": "available"
  },
  "viewer_state": {"is_read": false, "is_favorited": false, "is_disliked": false, "has_note": false},
  "availability": "active"
}
```

`content_kind`为text_article/image_article/video_link；封面可为null，不补造图片。视频条目还可含video_reference，但首版页面只声明external_link/placeholder能力，不返回虚构时长，不因有视频URL就宣称能播放或理解。正文媒体分别携带caption、credit和权限状态。

ArticleDetail在卡片基础上补充author、original_links、可用content_versions、文本blocks及允许的操作。已撤下资讯从公开列表移除；本人收藏／笔记／历史可保留最小元数据与withdrawn标记，正文和图片按权限关闭，已有笔记仍能查看。卡片与详情可选返回 `translation` 对象（language、status、machine_generated、title、summary、provider、model），只有状态为 ready 时才展示；机器译文不进入英文检索。

## 已读、兴趣与不感兴趣

| 方法 | 路径 | 请求与响应要点 |
| --- | --- | --- |
| GET | `/me/interests` | 当前主题、英文关键词、词典版本及revision |
| PUT | `/me/interests` | If-Match；完整替换topics与english_keywords，去重并校验长度；返回新revision及下次刷新生效说明 |
| GET | `/me/articles/{article_id}/state` | 当前已读、收藏、所属组、负反馈和笔记状态；不返回其他用户统计当作个人状态 |
| POST | `/me/reading-events` | client_event_id、article_id、event_type=detail_open，可带snapshot_id和client_occurred_at；同事件只记一次；成功更新is_read |
| PUT | `/me/articles/{article_id}/read-state` | 当前只接受is_read=false，用于标为未读；不删历史；不额外制造一次打开事件 |
| GET | `/me/history` | 每篇最近打开时间、当前状态、文章卡片；游标按last_opened_at和article_id |
| PUT | `/me/articles/{article_id}/feedback` | kind=not_interested，设定当前负反馈；同状态重复提交不重复加权 |
| DELETE | `/me/articles/{article_id}/feedback` | 撤销负反馈；已撤销仍成功；不自动改is_read，不强制重新插入当前页 |
| GET | `/me/feedback` | 当前有效负反馈及可撤销入口；仅本人 |

打开流程：GET详情 → 页面真正进入阅读场景 → POST打开事件。页面展示成功、事件保存失败时分别提示并重试原事件ID，不能假装后端已保存。为只读详情做的浏览器预取不产生事件。

建议负反馈即时隐藏个性化列表和当前用户所见的全球要闻，搜索、收藏、历史仍可主动找回并显示反馈状态。其他用户的公共名单及状态不被修改。数值降权、去重窗口和衰减留到推荐算法详细设计。

## 多组收藏与笔记

| 方法 | 路径 | 请求与响应要点 |
| --- | --- | --- |
| GET | `/me/favorites` | group_id或ungrouped、q、cursor；返回每个收藏及其全部group_ids，不重复文章 |
| PUT | `/me/articles/{article_id}/favorite` | 建立一次当前收藏；已存在时保持组关系，不用空请求覆盖已有分组；返回favorite_id、revision和group_ids |
| DELETE | `/me/articles/{article_id}/favorite` | 取消收藏及其全部组关系；保留笔记、已读和历史；不产生负反馈 |
| PUT | `/me/articles/{article_id}/favorite/groups` | If-Match使用收藏当前ETag；body为完整group_ids数组，原子替换多组归属；收藏不存在时409 FAVORITE_REQUIRED |
| GET | `/me/favorite-groups` | 本人分组及按收藏去重的数量；另返回全部／未分组数量 |
| POST | `/me/favorite-groups` | name；创建分组；名称冲突409 GROUP_NAME_EXISTS；不允许冒充两个系统视图名称 |
| PATCH | `/me/favorite-groups/{group_id}` | If-Match；只允许name和position等明确字段 |
| DELETE | `/me/favorite-groups/{group_id}` | If-Match；只删组及其关系；返回实际移除关系数、保留收藏数的说明 |
| GET | `/me/notes` | q、article_id、group_id、cursor；只列本人未删除笔记；组筛选只影响查找，不决定笔记所有权 |
| GET | `/me/articles/{article_id}/note` | 返回笔记和ETag；从未建立时404 NOTE_NOT_FOUND；已删除空壳返回status=deleted、body=null及新ETag |
| PUT | `/me/articles/{article_id}/note` | body；初建If-None-Match: *，编辑／显式重建If-Match；旧标签页不能覆盖新笔记或复活已删内容 |
| DELETE | `/me/articles/{article_id}/note` | If-Match；清空正文并返回deleted状态及新ETag；不影响收藏和分组 |

示例：勾选两个分组，只改归属关系：

```http
PUT /api/v1/me/articles/11111111-1111-4111-8111-111111111111/favorite/groups
Content-Type: application/json
If-Match: "favorite-example-r3"
X-CSRF-Token: <当前会话的防伪token>
```

```json
{
  "group_ids": [
    "55555555-5555-4555-8555-555555555555",
    "66666666-6666-4666-8666-666666666666"
  ]
}
```

服务端去重ID，校验全部组均属于本人，同事务更新；任何组无效返回404，不允许只保存一部分。删除全部勾选后该收藏进入未分组。修改组归属不新增收藏事件或推荐加分。

如果标签页A、B同时编辑笔记，A保存后revision变更，B使用旧ETag得到412，并保留其本地草稿供比较，不能自动用B覆盖A。客户端关闭／刷新造成的未保存草稿丢失，需要页面提示，不以数据库“写过一份”代替编辑保护。

## 推荐与全球要闻

| 方法 | 路径 | 请求与响应要点 |
| --- | --- | --- |
| POST | `/me/recommendation-snapshots` | Idempotency-Key；创建个人推荐任务及输入快照，返回202、snapshot_id、job_id |
| GET | `/me/recommendation-snapshots/latest` | 找本人最近完成且未过期的名单；不自动计算；不存在时404 RECOMMENDATION_NOT_READY |
| GET | `/me/recommendation-snapshots/{snapshot_id}` | cursor、limit；按固定rank翻页，并返回生成状态、版本及理由；过期410 SNAPSHOT_EXPIRED |
| GET | `/feeds/world` | 首次选最近可用的公共快照；cursor绑定同一快照；叠加当前用户状态，不按个人已读排除；暂无名单时503 FEED_NOT_READY |

创建任务的202只代表已持久受理；前端保留旧列表并轮询job。成功后整体切换到新名单，不把旧列表前半页与新列表后半页拼起来。生成失败保留旧列表并显示失败；没有旧列表时显示可重试状态。

新快照基于创建时冻结的个人状态与可追溯候选／特征。生成期间又发生阅读或兴趣变化，返回`profile_outdated=true`，新变化在下一轮刷新应用。接口不把版本变化解释成自动实时训练。

```json
{
  "snapshot_id": "33333333-3333-4333-8333-333333333333",
  "state": "succeeded",
  "generated_at": "2026-10-23T09:02:00+08:00",
  "profile_revision": 12,
  "profile_outdated": false,
  "algorithm": "hybrid",
  "data_digest": "example-manifest-digest",
  "items": [],
  "next_cursor": null,
  "has_more": false,
  "unread_exhausted": true,
  "warnings": [{"code": "NO_ELIGIBLE_UNREAD", "message": "当前可用的未读资讯不足。"}]
}
```

有内容时每项固定为rank、article（嵌套ArticleCard）和结构化reasons，例如matched_topic、matched_keyword、diversity_exploration及各自依据；不能让无关AI文案冒充算法解释。卡片带article_version_id，打开详情使用同版本，避免标题与依据版本混乱。D34确认少量跨主题探索，diversity_exploration理由仅用于实际探索编排项；比例和位置存入算法配置，不从前端请求任意覆盖。评分及实验口径见[推荐算法与实验设计](推荐算法与实验设计.md)。

翻页游标包含快照ID、最后扫描rank、有效期和筛选上下文，并签名防篡改。后续翻页不再排除新已读；负反馈、撤下和权限变化可即时隐藏条目但不重排，游标仍越过被隐藏的rank。一次扫描预算用尽时允许items为空但has_more=true，客户端按有限次数继续拉取，不凭空回填已读。

world由系统定时／管理变更触发生成。精选创建或撤回后排队更新后续名单；旧快照顺序不改，但精选失效后不继续显示有效精选标识。位置与有效期规则仍是方案建议。

## 个人模型配置与AI阅读

| 方法 | 路径 | 请求与响应要点 |
| --- | --- | --- |
| GET | `/model-protocols` | 返回后端确实实现的协议、模板和能力；文档提议的未来协议不得返回enabled=true |
| GET | `/me/model-config` | 当前协议、服务基础地址、模型、revision、has_secret、secret_hint及校验状态；不返回完整密钥 |
| PUT | `/me/model-config` | 初建If-None-Match: *，更新If-Match；protocol/base_url/model_name/api_key及有限高级选项；不隐式发起收费测试 |
| DELETE | `/me/model-config` | If-Match；清空密钥并使未发送任务失效；响应说明已发送请求可能仍完成／产生用量 |
| POST | `/me/model-config/validations` | Idempotency-Key、acknowledge_possible_usage=true；小型真实校验任务，202；使用当前配置revision |
| POST | `/me/ai-runs` | Idempotency-Key；article_id、article_version_id、output_language、输入策略及generation_mode；复用已有结果返回200，新任务返回202 |
| GET | `/me/ai-runs` | 本人按文章／版本查回已有结果；可指定completed优先的排序；读取不再次调用模型，即使配置已删除也可读仍允许保留的旧结果 |
| GET | `/me/ai-runs/{run_id}` | 任务状态、实际输入范围、协议／模型快照、结果、术语、引用及供应商实际返回的用量 |
| GET | `/me/ai-runs/{run_id}/input` | 可带segment_key；仅返回该结果实际输入中允许当前用户查看且仍保留的片段；不可用时明确标记 |
| POST | `/me/ai-runs/{run_id}/cancellations` | 提交本人 AI 任务取消意图；不承诺外部请求立即停止或不计用量 |
| DELETE | `/me/ai-runs/{run_id}` | 本稿建议提供本人结果清理；运行中先走取消流程，完成后清理私有输入输出及受控文件依赖；作为追问依据的根解读删除时一并关闭并清理依赖对话 |
| POST | `/me/article-conversations` | Idempotency-Key；以本人有效的root_run_id创建文章内对话；只建记录，不调用模型，201 |
| GET | `/me/article-conversations` | 按article_id／根解读查回本人的对话与到期状态，不调用模型 |
| GET | `/me/article-conversations/{conversation_id}` | 返回所属文章版本、根解读、revision、预计到期时间及可否继续提问 |
| GET | `/me/article-conversations/{conversation_id}/turns` | 按稳定seq翻页读取本人问题、回答、状态及引用，不返回过期内容 |
| POST | `/me/article-conversations/{conversation_id}/turns` | Idempotency-Key和If-Match；提交question，服务端组装上下文，202返回turn_id、run_id及job_id；同一请求重发复用原任务 |
| DELETE | `/me/article-conversations/{conversation_id}` | If-Match；关闭对话并清理问题、回答及私有上下文；阻止未发送请求，已发送请求仍可能产生用量 |

### 首版协议方案建议

先实现`openai_chat_completions`文本接口，DeepSeek作为配置模板之一；后续按需要增加Anthropic Messages、Gemini原生或Responses适配。这里只是本稿建议，尚未逐家联调，不声称所有兼容入口都具备同样能力。DeepSeek官方目前提供相应兼容调用示例，说明兼容协议路线可行，不代表本系统已通过测试。[官方接入说明](https://api-docs.deepseek.com/)

Base URL与固定接口路径分开处理。模型名称由用户按服务实际可用标识填写，不把可能变化的模型名写死。不能让任意headers／options覆盖认证、系统提示、目标地址或工具执行设置。

PUT配置时api_key为writeOnly；更新省略代表保留原密钥，空字符串拒绝；删除走DELETE。协议、地址、模型或密钥变化都增加revision并使旧校验失效。原生能力不同的接口返回UNSUPPORTED_PROTOCOL／UNSUPPORTED_CAPABILITY，不暗中改用其他用户配置。

初建必须提供密钥；修改协议或Base URL时也必须重新显式提供密钥，不能把原密钥自动发往新的服务地址。只改同一服务的模型名称可以保留原密钥。需要发起新的模型请求而没有配置时返回409 MODEL_CONFIG_REQUIRED；查回已有结果不要求有效密钥，配置校验和读取不会借用他人凭据。

外部地址检查协议、解析IP、重定向和实际连接目标；默认不允许环回、私网和云元数据目标。自托管模型需要管理员明确配置允许范围，不能因用户填了URL就允许任意网络访问。检查思路参考[OWASP SSRF建议](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)。

### AI请求与结果

```json
{
  "article_id": "11111111-1111-4111-8111-111111111111",
  "article_version_id": "22222222-2222-4222-8222-222222222222",
  "operation": "article_explanation",
  "generation_mode": "reuse_or_create",
  "input_strategy": "prefer_body_allow_summary",
  "output_language": "zh-CN"
}
```

手动生成、保存查回、再次打开复用及主动重新生成已由D27确认；默认中文讲解、英文原句引用见D28；解读与背景术语在同次生成请求中一并返回并保存见D29。output_language省略时默认zh-CN，结果保存该字段；citation.quote保留实际输入中的英文原句，不用中文译文代替引用核对。D32将文章内连续追问纳入首版，采用下述文章对话接口；不发送个人笔记、不自动联网补充背景，不跨用户复用私人输入或结果。独立于文章的自由聊天不在本轮扩展范围。

文章解读请求一并要求claims与terms，卡片使用同一run_id和input_id。切换背景术语面板或打开某张卡片，只读取GET结果中的terms，不另建生成接口，也不逐术语调用模型。没有可用术语可返回terms=[]；响应中缺失或不可用的卡片部分转换为明确警告，不以额外模型请求自动补齐，也不强行生成不存在的概念。已有可用解读按结果质量规则保留，是否重新生成由用户决定。

打开文章只用GET查回本人已有结果，不调用POST生成。generation_mode默认reuse_or_create：明确点击生成时，服务端先在当前用户、所选文章版本、操作及输出语言范围查找允许保留的成功结果；存在则200返回reused=true和原run_id，尚无结果才校验当前配置并受理任务。查找已保存结果及在途请求时使用同一受控锁复核，防止并发点击绕过复用；仅更换配置或升级提示不使旧结果自动失效。

generation_mode=regenerate仅由明确的重新生成操作提交，使用新幂等键，界面提示可能新增用量。网络重发仍使用本次原键。原文版本变化时，先显示旧结果及版本提示，由用户主动决定是否对新版本重新生成；不得在后台自动收费更新。已有摘要解读、后来取得正文时也遵循此规则。新请求失败或结果不确定，不覆盖旧成功结果。D30确认到期自动清理解读、卡片及对应私人依据副本，收藏和个人笔记保留；D31确认保留期限为90天，计时建议从各次生成成功时开始，读取和复用不续期，主动重新生成的结果单独计时。结果响应增加retention_until与availability；到期后详情只返回expired状态、到期时间和必要元数据，不返回已过期内容，输入接口也不再返回到期依据。列表可保留无正文的过期记录供辨认；复用仅匹配仍有效的结果。材料权限要求更早清理时优先执行，公共正文按来源策略管理。到期或用户删除均不会触发自动重建，只有用户再次明确点击生成才可能新增调用。

任务绑定本人配置revision。材料准备形成独立input_id后，保存实际段落与输入散列；没有正文就summary，正文不全／裁剪就partial，不能仅凭URL标full。只有标题、材料太短或为空时，不调用模型并记录INSUFFICIENT_INPUT。视频只有简介时只按简介解读，不根据封面或URL声称已经理解视频。

同一用户、文章版本、配置revision、输出语言和操作已存在未结束任务时，返回409 AI_ALREADY_RUNNING及本人已有run_id；通过受控锁／唯一active_key防止并发点击创建两个请求。uncertain任务不自动放开重复发送，明确再次尝试需确认可能重复用量并建立新run。

结果的核心结构示意：

```json
{
  "run_id": "88888888-8888-4888-8888-888888888888",
  "state": "succeeded",
  "machine_generated": true,
  "output_language": "zh-CN",
  "input": {
    "input_id": "99999999-9999-4999-8999-999999999999",
    "scope": "partial",
    "evidence_availability": "retained",
    "truncated": true
  },
  "claims": [{
    "claim_id": "claim-1",
    "type": "article_statement",
    "text": "示例结论，不能作为真实新闻。",
    "citations": [{
      "segment_key": "p001",
      "quote": "Example input text.",
      "start": 0,
      "end": 19,
      "validation_status": "text_match"
    }]
  }],
  "terms": [{
    "term": "Example term",
    "plain_explanation": "示例解释。",
    "example": "一个帮助理解的例子。",
    "basis_type": "model_knowledge_unverified",
    "citations": [],
    "uncertainty": "未取得外部核验资料。"
  }],
  "usage": {"input_tokens": null, "output_tokens": null, "source": "unavailable"},
  "quality_status": "completed_with_warnings"
}
```

引文坐标采用Unicode字符半开区间[start,end)，本例19个字符；前端与后端使用同一规范文本和转换规则，不直接使用JavaScript UTF-16索引处理所有字符。claim.type区分article_statement/author_opinion/model_explanation/model_inference。

出现未匹配引用时，任务可完成但quality_status明确有警告；该引用显示unresolved且不可标成已核对依据。结构非法、空返回或截断导致无法形成有效结果时任务失败，不能显示空白成功。输入过期后返回不可定位说明，仍保留的旧输入不被新正文替换。

用量只记录服务实际返回信息。供应商不提供时为null，不作0 token；未维护并核对价格表时不展示精确费用。结果不确定、取消或超时也可能产生费用，不自动盲重试。

### 文章内连续追问

用户已在D32确认首版实现，交互、上下文、并发、期限和失败语义见[文章内追问设计](文章内追问设计.md)。对话随原解读到期且不续期已在D33确认，其余为方案建议，不代表接口已实现。

创建对话只传root_run_id，根解读必须属于本人、已成功且未过期。提交问题只传question，客户端不能提交任意角色消息、系统提示、他人输入ID或历史正文。服务端校验If-Match并固定本轮上下文清单，再原子创建turn、operation=article_followup的ai_run、private任务及幂等记录。幂等重放先核对归属、请求摘要和资源当前可用性，返回原任务，不因旧If-Match再建任务；新请求版本冲突才返回412。

同一对话一次只受理一个在途回答；running／queued／uncertain时新问题返回409 CONVERSATION_BUSY，并带本人任务标识。每个问题都是用户主动的新生成操作，读取和创建空对话均不调用模型；不因问题文字相同而跨轮复用答案。取消与显式重试沿用统一任务接口，重试建立关联新turn和新run，不覆盖旧问题及未知状态；可能重复用量须明确确认。

回答采用answer_blocks数组，块含type、text和citations，引用仍绑定本轮实际ai_input段落并逐项核对。operation=article_explanation保留原claims／terms结构；article_followup不重新生成整套术语卡片。保存context_manifest、输入范围及裁剪说明、模型配置revision、用量和质量状态；旧AI回答和用户提问不能当作英文原文证据。

对话和轮次按D33共用根解读到期时间，GET／POST不延长retention_until。根解读或原文依据过期时拒绝新问题并给出AI_CONTEXT_EXPIRED／EVIDENCE_UNAVAILABLE，不自动取新正文或重新生成。新回答落库前再次检查删除、到期与租约，晚到内容不能复活已清理对话。清理响应只保留必要状态，不返回问题／回答正文。

## 统一任务接口与状态

| 方法 | 路径 | 请求与响应要点 |
| --- | --- | --- |
| GET | `/me/jobs` | 只列本人private任务，过滤类型及状态 |
| GET | `/me/jobs/{job_id}` | 本人任务状态、进度、脱敏错误和result_ref；不能读取system或他人任务 |
| POST | `/me/jobs/{job_id}/cancellations` | Idempotency-Key；提交取消意图，不承诺外部请求立刻停止或不收费 |
| POST | `/me/jobs/{job_id}/retries` | Idempotency-Key；仅受支持失败类型；若可能重复收费需acknowledge_possible_duplicate_usage=true；创建新关联任务，不覆盖旧尝试 |
| GET | `/admin/jobs` | 仅system任务的管理列表；不包含用户私人AI请求与正文 |
| GET | `/admin/jobs/{job_id}` | system任务详情、尝试及脱敏失败信息；管理员仍不能借该入口读取私有输入 |
| POST | `/admin/jobs/{job_id}/cancellations` | 管理system任务的取消意图 |
| POST | `/admin/jobs/{job_id}/retries` | 重试可恢复的system任务；新任务关联原任务并审计 |

任务类型决定权限，接口路径不是唯一判断条件；/me与/admin都必须检查scope和owner。管理员只看私有任务汇总运行数量等必要指标，默认没有查任意私人任务详情的管理路由。

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    queued --> cancelled
    running --> succeeded
    running --> failed
    running --> retry_wait: 可安全自动重试
    retry_wait --> queued
    running --> uncertain: 请求可能已发送但结果未知
    running --> cancel_requested
    cancel_requested --> cancelled: 确认停止
    cancel_requested --> succeeded: 已完成且结果取得
    cancel_requested --> uncertain: 外部结果不明
    retry_wait --> cancelled
```

取消和完成的竞态由当前任务持有者原子更新；succeeded不能随后变回running。网络调用前先持久记录dispatch_started；此后失联的模型请求保守进入uncertain，即使实际可能尚未送出，也不冒险自动重复收费。明确未发送的可重试失败，与供应商已接受但未知结果分开。

手动重试创建新job及该类型对应的新业务对象（例如新ai_run或新feed_snapshot），返回新的引用并记录retry_of_job_id；不只克隆job却仍指向旧业务对象。重试原材料需再次校验配置及保留权限；材料／配置已变时拒绝并引导从原业务入口明确重新提交。

读取／处理类任务可按策略重试，设置最大次数和退避；AI及配置校验不按普通GET采集的重试规则处理。attempt进度、lease和已执行外部动作不能仅靠浏览器的“正在加载”表示。具体并发上限和轮询间隔作为运行配置，不承诺固定吞吐量。

## 管理端接口

以下均要求管理员角色及对应system对象范围。管理页面A01—A11是信息分区，不意味着每页只有一个接口。

| 方法 | 路径 | 主要用途 |
| --- | --- | --- |
| GET | `/admin/overview` | 来源、资讯、近期采集与失败任务汇总，带统计时间；不暴露私人笔记或密钥 |
| GET | `/admin/sources` | 来源配置、调度与最近状态，鉴权字段脱敏 |
| POST | `/admin/sources` | 创建配置；name、feed_url、default_topic、schedule、rights_policy；仅校验字段，网络验证／采集另走显式任务 |
| PATCH | `/admin/sources/{source_id}` | If-Match；修改、启停、默认主题及权限配置，生成revision并审计 |
| POST | `/admin/sources/{source_id}/ingest-jobs` | Idempotency-Key；提交该来源的采集任务，202 |
| GET | `/admin/ingest-batches` | 按来源／状态列批次 |
| GET | `/admin/ingest-batches/{batch_id}` | 版本、计数、时间和业务结果 |
| GET | `/admin/ingest-batches/{batch_id}/items` | 分页查看条目结论及异常，原始材料按权限限制 |
| GET | `/admin/data-quality` | 必须指定scope=global/batch及适用batch_id，分别返回对应口径的分布与缺失统计 |
| GET | `/admin/articles` | 有效／撤下资讯及来源查询 |
| GET | `/admin/articles/{article_id}/origins` | 多来源出处与去重关联 |
| PATCH | `/admin/articles/{article_id}/display-state` | If-Match；撤下／恢复并记录原因；不物理删除个人笔记 |
| GET | `/admin/algorithm-configs` | 三类算法及不可变配置版本 |
| POST | `/admin/algorithm-configs` | 创建经schema校验的新参数版本，不覆盖旧快照 |
| GET | `/admin/runtime-config` | 当前个人推荐／要闻策略、特征版本与revision |
| PATCH | `/admin/runtime-config` | If-Match；原子切换已就绪版本，禁止激活未完成特征模型 |
| GET | `/admin/feature-models` | 在线特征词表、拟合范围、状态与文件校验值 |
| POST | `/admin/feature-models` | 从当前有效文章构建版本化 TF-IDF 词表/IDF；可显式 activate，返回文档数与词表大小 |
| GET | `/admin/curations` | 精选列表、时间范围及状态 |
| POST | `/admin/curations` | article_id、priority、starts_at、ends_at?，校验后创建 |
| PATCH | `/admin/curations/{curation_id}` | If-Match；修改期限／优先级或撤回；生成后续要闻更新任务 |
| GET | `/admin/datasets` | 研究数据集来源和说明 |
| POST | `/admin/datasets/{dataset_id}/import-jobs` | Idempotency-Key；仅允许预登记下载源或受控导入文件ID，不接收任意路径／URL |
| GET | `/admin/dataset-versions` | 数据版本、质量和准备状态 |
| GET | `/admin/dataset-versions/{version_id}` | 文件散列、划分、样本数与解析版本 |
| GET | `/admin/experiment-protocols` | 候选、拟合、负例、时间及指标口径 |
| POST | `/admin/experiment-protocols` | 创建经固定模型验证的新协议版本；不允许上传任意Python表达式执行 |
| POST | `/admin/experiment-runs` | Idempotency-Key；就绪数据版本、协议、算法和参数，202；部署代码版本由服务端记录 |
| GET | `/admin/experiment-runs` | 列表、状态与用途标识 |
| GET | `/admin/experiment-runs/{run_id}` | 配置、环境、任务与复现信息 |
| GET | `/admin/experiment-runs/{run_id}/metrics` | 仅实际产生的指标、有效／跳过数量、口径和原因 |
| GET | `/admin/experiment-runs/{run_id}/cases` | 受控失败及边界样例 |
| GET | `/admin/experiment-comparisons` | 有上限的run_ids；比较数据／协议hash，口径不同返回comparable=false及原因，不直接混合排名 |
| GET | `/admin/users` | 账号、角色、启停状态；不带个人模型／内容 |
| POST | `/admin/users` | username、display_name、role、initial_password；密码writeOnly，要求首次修改 |
| PATCH | `/admin/users/{user_id}` | If-Match；角色／状态等白名单字段；禁止停用或降级最后一个可用管理员 |
| POST | `/admin/users/{user_id}/password-resets` | Idempotency-Key；管理员提交 `new_password`（writeOnly），写入新临时密码、强制修改、撤销会话；响应与日志不回显密码 |
| GET | `/admin/translation-config` | 读取系统翻译开关、Base URL、模型、has_key/key_hint、revision/ETag；不返回密钥 |
| PUT | `/admin/translation-config` | If-Match（首次 If-None-Match:*）；保存 OpenAI 兼容地址、模型与 writeOnly api_key；密钥加密存储、更换地址必须重新提供密钥 |
| GET | `/admin/audit-events` | 查看必要脱敏管理审计 |
| POST | `/admin/cleanup-previews` | 创建受控清理范围的预览任务，返回候选、依赖、影响数量及plan_digest |
| POST | `/admin/cleanup-jobs` | Idempotency-Key；带preview_id、plan_digest及明确确认字段；过期或依赖变化返回PREVIEW_STALE，不按旧预览继续删 |

清理范围为服务端枚举，例如过期临时文件、过期材料、旧快照、指定实验版本；不接受SQL条件或操作系统路径。预览结果通过受控artifact记录，执行时重新检查引用和权限。账号、笔记、凭据及运行中的任务不因“清理新闻”被隐式删除。

实验指标如AUC、nDCG@5、Precision@K、Recall@K、覆盖率、多样性及耗时的定义由experiment_protocol固定；API不对undefined指标填0，也不把MIND点击结果当作AI正确性／认知提升证据。数据来源与报告边界遵守F21—F23。

## 页面、接口与表的对应

| 页面／流程 | 主要接口组 | 数据组 | 需求 |
| --- | --- | --- | --- |
| R01登录与管理员开户 | auth、admin/users | users、sessions、audit_events | F01、F02 |
| R02双信息流 | recommendation-snapshots、feeds/world | algorithm_configs、feature_models、feed_snapshots/items、curations | F08—F13、F20 |
| R03发现与搜索 | articles、topics、sources、media | articles/versions/origins/media及个人状态 | F04、F05、F07 |
| R04图文阅读 | article详情、reading-events、read-state、similar | content_versions、user_events/states、相似关系 | F05、F07、F10、F12、F13 |
| R04 AI、术语与依据 | model-config、ai-runs、me/jobs | model_configs、ai_inputs/segments、ai_runs、jobs | F16—F19 |
| R05收藏多组 | favorites、favorite-groups、favorite/groups | favorites、favorite_groups/items | F02、F14 |
| R06笔记 | notes、article/note | notes及本人关系 | F02、F15 |
| R07—R10个人区域 | history、interests、feedback、model-config | user_interests/events/states及模型配置 | F10、F11、F13、F16 |
| A01—A04采集与质量 | overview、sources、ingest、data-quality、admin/articles | ingest_batches/items、sources、articles等 | F03—F06、F24 |
| A05—A06策略与编排 | algorithm-configs、runtime-config、curations | 算法、特征、快照与精选 | F08、F20、F24 |
| A07—A09数据与实验 | datasets、experiment-protocols/runs/comparisons | lab各表及受控文件 | F21—F23 |
| A10—A11任务与账号 | admin/jobs、admin/users、audit、cleanup | jobs/attempts、users、artifacts、audit_events | F01、F19、F24 |
| 交付与长期运行 | 运行、恢复与实验复现材料，不强行设计普通用户页面 | 数据库／文件／保护密钥的恢复清单 | F25、F26 |

## 进入实现前的契约校验

1. 将确认的DTO、请求模型和错误码整理为OpenAPI；由同一后端模型生成前端类型，避免本稿和实现各有一份不一致的定义。
2. 用F编号与页面流程准备有意义的接口场景：跨用户越权、重复提交、版本冲突、材料过期、任务重启和不可计算指标。
3. 用实际提供商和测试账号验证协议、引用检查与用量读取；本稿没有真实密钥、收费调用或性能验收结果。
4. 单篇单份笔记、多组收藏、AI触发／保存复用、默认中文讲解及卡片一并生成保存已确认；到期自动清理已确认，90天期限已确认，后续核对计时、清理与异常场景，再冻结迁移和公开接口版本。

本稿是后续实现依据的候选版本；路径和字段出现于文档，不等于接口已经可调用。
