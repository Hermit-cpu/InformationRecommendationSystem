# 阅读端前端第一阶段实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立正式Vue前端，以固定模拟数据完成美观、响应式的首页双信息流、发现搜索和文章阅读工作区。

**Architecture:** 页面通过catalog、feed、reading服务访问数据，mock与http实现相同契约；Pinia仅保存跨页信息流和返回记忆。文章、版本、来源、正文和推荐快照严格沿用API与数据库语义，版面组件不改变推荐rank。

**Tech Stack:** Vue 3、TypeScript、Vite、Vue Router、Pinia、原生fetch、Vitest、Vue Test Utils、Playwright、ESLint、Prettier。

**Spec:** `docs/design/reader-frontend-phase-1-design.md`

## Global Constraints

- 仅实现阶段1阅读端；不实现真实登录、收藏保存、笔记、AI生成、推荐算法、管理后台或数据库。
- 所有API对象使用`snake_case`，ID为合法UUID字符串，时间为带时区ISO 8601；`null`、0和`[]`不得混用。
- 模拟数据固定且可重复，页面持续显示“模拟数据”；不得生成看似真实的新闻事实、算法成绩或真实密钥输入。
- 推荐分页绑定同一`snapshot_id`；刷新失败保留旧名单，真实http失败不得回退mock。
- 视觉采用编辑式信息布局、冷白底色、深蓝文字、青绿强调、无衬线UI与Georgia英文长正文；不使用管理式阅读侧栏。
- 检查375、768、1280px；键盘焦点、图片替代文本、弹窗焦点恢复和减少动态效果必须可用。
- 遵守仓库AGENTS.md；不修改用户已改动的`docs/design/prototype/app.js`，不创建提交、分支或推送，只stage明确授权时自己修改的文件。

## File Map

- 工程与检查：`frontend/package.json`、`frontend/vite.config.ts`、`frontend/tsconfig*.json`、`frontend/eslint.config.js`、`frontend/.gitignore`。
- 契约与服务：`src/contracts/{article,feed,common}.ts`、`src/services/{types,index}.ts`、`src/services/mock/{fixtures,services}.ts`、`src/services/http/client.ts`。
- 应用与视觉：`src/app/{main.ts,router.ts,ReaderLayout.vue}`、`src/styles/{tokens,base,reader}.css`。
- 功能：`src/features/feed/`、`src/features/catalog/`、`src/features/article/`、`src/stores/reader.ts`。
- 页面与测试：`src/pages/reader/`、`src/components/`、`frontend/tests/`。

---

### Task 1: 工程骨架与API契约

**Files:**
- Create: `frontend/package.json`、`frontend/vite.config.ts`、`frontend/tsconfig.json`、`frontend/src/app/main.ts`
- Create: `frontend/src/contracts/common.ts`、`frontend/src/contracts/article.ts`、`frontend/src/contracts/feed.ts`
- Test: `frontend/tests/contracts.test.ts`

**Interfaces:**
- Produces: `CursorPage<T>`、`Problem`、`ArticleCard`、`ArticleDetail`、`FeedSnapshot`、`FeedItem`和`ViewerState`，供所有后续任务使用。

- [ ] **Step 1: 建立工程与检查脚本**

`package.json`声明`dev`、`build`、`typecheck`、`lint`、`format:check`、`test:unit`、`test:e2e`，采用准备文档核定的Vue 3、TypeScript、Vite、Router、Pinia及测试依赖。Vite使用Vue插件，测试环境为`jsdom`，开发地址为`127.0.0.1:5173`。

- [ ] **Step 2: 写失败的契约测试**

```ts
import { describe, expect, it } from 'vitest'
import type { ArticleCard } from '../src/contracts/article'
import type { FeedSnapshot } from '../src/contracts/feed'

describe('reader contracts', () => {
  it('keeps nested feed items and nullable publication dates', () => {
    const article = { article_id: crypto.randomUUID(), published_at: null } as ArticleCard
    const snapshot = { items: [{ rank: 1, article, reasons: [] }] } as FeedSnapshot
    expect(snapshot.items[0].article.published_at).toBeNull()
  })
})
```

- [ ] **Step 3: 运行测试确认失败**

Run: `pnpm test:unit -- contracts.test.ts`
Expected: FAIL，提示契约模块不存在。

- [ ] **Step 4: 实现精确契约**

```ts
export type ISODateTime = string
export type UUID = string
export interface CursorPage<T> { items: T[]; next_cursor: string | null; has_more: boolean }
export interface Problem { type: string; title: string; status: number; code: string; detail: string; request_id: string; retryable: boolean }
export interface ViewerState { is_read: boolean; is_favorited: boolean; is_disliked: boolean; has_note: boolean }
export interface SourceSummary { id: UUID; name: string; language: string; availability: 'available' | 'unavailable' }
export interface ArticleCard {
  article_id: UUID; article_version_id: UUID; title: string; summary: string | null
  topic: { code: string; label: string; dictionary_version: string } | null
  sources: SourceSummary[]; published_at: ISODateTime | null
  date_quality: 'valid' | 'missing' | 'invalid'; first_seen_at: ISODateTime
  content_kind: 'text_article' | 'image_article' | 'video_link'
  cover: { media_id: UUID; url: string; alt: string; credit: string | null; availability: string } | null
  viewer_state: ViewerState; availability: 'active' | 'withdrawn' | 'unavailable'
}
export interface FeedItem { rank: number; article: ArticleCard; reasons: { code: string; message: string; basis: Record<string, unknown> }[] }
export interface FeedSnapshot {
  snapshot_id: UUID; state: 'queued' | 'running' | 'succeeded' | 'failed'
  generated_at: ISODateTime | null; profile_revision: number; profile_outdated: boolean
  algorithm: string; data_digest: string; items: FeedItem[]; next_cursor: string | null
  has_more: boolean; unread_exhausted: boolean; warnings: { code: string; message: string }[]
}
```

`ArticleDetail`扩展`ArticleCard`，增加`author`、`original_links`、`content_versions`和`allowed_actions`；`TextBlock`只接受`paragraph`、`heading`、`image_caption`。

- [ ] **Step 5: 验证工程**

Run: `pnpm install && pnpm test:unit -- contracts.test.ts && pnpm typecheck`
Expected: 依赖安装成功，测试与类型检查PASS，生成一份`pnpm-lock.yaml`。

### Task 2: 固定模拟数据与统一服务

**Files:**
- Create: `frontend/src/services/types.ts`、`frontend/src/services/index.ts`
- Create: `frontend/src/services/mock/fixtures.ts`、`frontend/src/services/mock/services.ts`
- Create: `frontend/src/services/http/client.ts`
- Test: `frontend/tests/mock-services.test.ts`

**Interfaces:**
- Consumes: Task 1契约。
- Produces: `services.catalog.list(params)`、`services.feed.latest(kind)`、`services.feed.page(snapshotId,cursor)`、`services.feed.refresh()`、`services.reading.detail(id)`、`services.reading.similar(id)`、`services.reading.open(id,snapshotId)`。

- [ ] **Step 1: 写失败的服务测试**

```ts
import { describe, expect, it } from 'vitest'
import { createMockServices } from '../src/services/mock/services'

describe('mock reader services', () => {
  it('keeps one article per snapshot and stable cursor pages', async () => {
    const services = createMockServices()
    const feed = await services.feed.latest('personal')
    expect(new Set(feed.items.map(item => item.article.article_id)).size).toBe(feed.items.length)
    const page = await services.feed.page(feed.snapshot_id, feed.next_cursor)
    expect(page.items.every(item => !feed.items.some(first => first.article.article_id === item.article.article_id))).toBe(true)
  })

  it('does not replace publication date with first seen date', async () => {
    const result = await createMockServices().catalog.list({ q: '', topic: 'science', sort: 'latest' })
    expect(result.items.some(item => item.date_quality === 'missing' && item.published_at === null)).toBe(true)
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pnpm test:unit -- mock-services.test.ts`
Expected: FAIL，提示`createMockServices`不存在。

- [ ] **Step 3: 定义服务签名与固定数据**

```ts
export interface CatalogParams { q: string; topic?: string; source_id?: UUID; content_kind?: ArticleCard['content_kind']; sort: 'latest' | 'relevance'; cursor?: string; limit?: number }
export interface ReaderServices {
  catalog: { list(params: CatalogParams): Promise<CursorPage<ArticleCard>> }
  feed: {
    latest(kind: 'personal' | 'world'): Promise<FeedSnapshot>
    page(snapshotId: UUID, cursor: string | null): Promise<FeedSnapshot>
    refresh(): Promise<FeedSnapshot>
  }
  reading: {
    detail(articleId: UUID): Promise<ArticleDetail>
    similar(articleId: UUID): Promise<ArticleCard[]>
    open(articleId: UUID, snapshotId: UUID | null): Promise<{ is_read: boolean }>
  }
}
```

`fixtures.ts`建立12篇明确虚构文章、两个个人快照、公共要闻和正文版本。每篇使用固定UUID；覆盖缺图、坏图、缺日期、无摘要、视频、相似报道、撤回和材料不可用。所有图片使用`src/assets`本地示意图及出处说明。

- [ ] **Step 4: 实现确定性mock和http边界**

`paginate`只按rank切片，游标为固定快照内偏移；`refresh`返回另一个完整固定快照。`open`仅在调用时修改内存`is_read`。场景参数显式选择`normal`、`refresh-failed`、`snapshot-expired`和`insufficient`。

```ts
export function paginate(snapshot: FeedSnapshot, cursor: string | null, limit = 6): FeedSnapshot {
  const offset = cursor === null ? 0 : Number.parseInt(cursor, 10)
  if (!Number.isInteger(offset) || offset < 0) throw new Error('INVALID_CURSOR')
  const items = snapshot.items.slice(offset, offset + limit)
  const nextOffset = offset + items.length
  return { ...snapshot, items, next_cursor: nextOffset < snapshot.items.length ? String(nextOffset) : null, has_more: nextOffset < snapshot.items.length }
}
```

`http/client.ts`提供原生fetch、Problem转换和`VITE_API_BASE=/api/v1`；模式由`VITE_DATA_MODE=mock/http`选择，http异常只向上传递。

- [ ] **Step 5: 验证服务**

Run: `pnpm test:unit -- mock-services.test.ts && pnpm typecheck`
Expected: 两项测试及类型检查PASS；分页无重复，缺失发布日期保持`null`。

### Task 3: 设计系统、路由与阅读布局

**Files:**
- Create: `frontend/src/styles/tokens.css`、`frontend/src/styles/base.css`、`frontend/src/styles/reader.css`
- Create: `frontend/src/app/router.ts`、`frontend/src/app/ReaderLayout.vue`
- Create: `frontend/src/components/SiteHeader.vue`、`frontend/src/components/SiteFooter.vue`、`frontend/src/components/AppDialog.vue`
- Create: `frontend/src/pages/reader/NotFoundPage.vue`
- Test: `frontend/tests/app-dialog.test.ts`

**Interfaces:**
- Produces: `/`、`/discover`、`/articles/:articleId`路由；`AppDialog`的`open`、`close`事件与焦点恢复；全局设计变量。

- [ ] **Step 1: 写失败的弹窗可访问性测试**

```ts
import { mount } from '@vue/test-utils'
import { expect, it } from 'vitest'
import AppDialog from '../src/components/AppDialog.vue'

it('labels the dialog and exposes a close action', async () => {
  const wrapper = mount(AppDialog, { props: { open: true, title: '视频尚未支持' }, slots: { default: '仅展示外部视频信息。' } })
  expect(wrapper.get('[role="dialog"]').attributes('aria-label')).toBe('视频尚未支持')
  await wrapper.get('[aria-label="关闭对话框"]').trigger('click')
  expect(wrapper.emitted('close')).toHaveLength(1)
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pnpm test:unit -- app-dialog.test.ts`
Expected: FAIL，提示组件不存在。

- [ ] **Step 3: 实现布局、弹窗和设计变量**

核心变量固定如下，组件只引用变量：

```css
:root {
  --color-canvas: #f6f8f8; --color-surface: #ffffff; --color-ink: #122b3d;
  --color-accent: #087f8c; --color-muted: #667784; --color-line: #dce4e8;
  --color-info: #eef4f5; --font-ui: Inter, "Segoe UI", "Microsoft YaHei", sans-serif;
  --font-reading: Georgia, "Times New Roman", serif;
  --content-max: 1320px; --radius-sm: 5px; --space-page: clamp(18px, 3vw, 40px);
}
```

`ReaderLayout`持续显示模拟标识、刊头、栏目导航、搜索和页尾。`AppDialog`使用原生`dialog`，支持Escape、触发焦点恢复与`aria-label`。个人入口仅显示“后续阶段开放”，不链接空页面。

- [ ] **Step 4: 建立响应式骨架**

```css
.reader-wrap { width: min(calc(100% - 2 * var(--space-page)), var(--content-max)); margin-inline: auto; }
.reader-lead-grid { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, .85fr) minmax(0, .75fr); gap: 26px; }
.reader-workspace { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 48px; }
@media (max-width: 900px) { .reader-lead-grid { grid-template-columns: 1.4fr 1fr; } .reader-briefs { grid-column: 1 / -1; } }
@media (max-width: 640px) { .reader-lead-grid, .reader-workspace { grid-template-columns: 1fr; } .reader-secondary { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { scroll-behavior: auto !important; transition-duration: .01ms !important; } }
```

- [ ] **Step 5: 验证组件和构建**

Run: `pnpm test:unit -- app-dialog.test.ts && pnpm typecheck && pnpm build`
Expected: 弹窗测试、类型检查和生产构建PASS。

### Task 4: 首页双信息流与稳定快照

**Files:**
- Create: `frontend/src/stores/reader.ts`
- Create: `frontend/src/features/feed/FeedTabs.vue`、`frontend/src/features/feed/LeadStory.vue`、`frontend/src/features/feed/ArticleCard.vue`
- Create: `frontend/src/pages/reader/HomePage.vue`
- Test: `frontend/tests/home-feed.test.ts`

**Interfaces:**
- Consumes: `services.feed`、ReaderLayout、设计变量。
- Produces: 首页快照状态、`openArticle(articleId)`来源记忆和稳定分页。

- [ ] **Step 1: 写失败的刷新与分页测试**

```ts
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, it, vi } from 'vitest'
import type { FeedSnapshot } from '../src/contracts/feed'
import { services } from '../src/services'
import { useReaderStore } from '../src/stores/reader'

vi.mock('../src/services', () => ({ services: { feed: { refresh: vi.fn() } } }))
beforeEach(() => setActivePinia(createPinia()))

it('retains the previous snapshot when refresh fails', async () => {
  const store = useReaderStore()
  store.snapshot = { snapshot_id: '11111111-1111-4111-8111-111111111111', items: [{ rank: 1 }] } as FeedSnapshot
  vi.mocked(services.feed.refresh).mockRejectedValue(new Error('network'))
  await store.refresh()
  expect(store.snapshot.snapshot_id).toBe('11111111-1111-4111-8111-111111111111')
  expect(store.error).toBe('推荐暂时无法刷新，请稍后重试')
})
```

`useReaderStore`公开`snapshot: Ref<FeedSnapshot | null>`、`error: Ref<string | null>`和`refresh(): Promise<void>`；`refresh`捕获服务异常并写入`error`，不得清空`items`、`next_cursor`或滚动记忆。

- [ ] **Step 2: 运行测试确认失败**

Run: `pnpm test:unit -- home-feed.test.ts`
Expected: FAIL，提示store不存在。

- [ ] **Step 3: 实现首页和卡片**

首页按rank分配第1项主报道、第2—3项次要报道、第4—6项短讯，其余进入继续阅读；不得 slice 后重新排序。卡片显示主题、标题、摘要、来源、可空日期、已读状态和示例推荐理由；`cover=null`与图片加载失败都移除媒体列。

```vue
<time v-if="article.published_at" :datetime="article.published_at">{{ formatDate(article.published_at) }}</time>
<span v-else>发布时间缺失</span>
<span v-if="article.viewer_state.is_read">已读</span>
```

刷新中保留旧名单；成功整体替换；失败显示可重试提示；`unread_exhausted`显示“暂无更多未读资讯”，不得回填已读。

- [ ] **Step 4: 验证首页**

Run: `pnpm test:unit -- home-feed.test.ts && pnpm typecheck`
Expected: 刷新失败保留旧快照，类型检查PASS。

### Task 5: 发现页搜索筛选与旧响应防护

**Files:**
- Create: `frontend/src/features/catalog/DiscoverFilters.vue`、`frontend/src/features/catalog/request-sequence.ts`
- Create: `frontend/src/pages/reader/DiscoverPage.vue`
- Test: `frontend/tests/discover.test.ts`

**Interfaces:**
- Consumes: `services.catalog.list`、ArticleCard。
- Produces: query同步、`RequestSequence`和可恢复的空／错误状态。

- [ ] **Step 1: 写失败的乱序测试**

```ts
import { expect, it } from 'vitest'
import { RequestSequence } from '../src/features/catalog/request-sequence'

it('accepts only the newest request', () => {
  const sequence = new RequestSequence()
  const oldRequest = sequence.next()
  const newRequest = sequence.next()
  expect(sequence.isCurrent(oldRequest)).toBe(false)
  expect(sequence.isCurrent(newRequest)).toBe(true)
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pnpm test:unit -- discover.test.ts`
Expected: FAIL，提示`RequestSequence`不存在。

- [ ] **Step 3: 实现查询与筛选**

```ts
export class RequestSequence {
  private current = 0
  next(): number { this.current += 1; return this.current }
  isCurrent(request: number): boolean { return request === this.current }
}
```

`DiscoverPage`从route.query读取`q`、`topic`、`source`、`kind`和`sort`；无查询时强制`latest`，有查询才允许`relevance`。每次查询调用`next()`，响应写入前检查`isCurrent`。空结果显示“没有找到符合条件的资讯”，失败显示“资讯暂时无法加载”，两者均保留筛选条件。

- [ ] **Step 4: 验证发现页**

Run: `pnpm test:unit -- discover.test.ts && pnpm typecheck`
Expected: 旧请求不被接受，类型检查PASS。

### Task 6: 文章阅读工作区与返回记忆

**Files:**
- Create: `frontend/src/features/article/ArticleBlocks.vue`、`frontend/src/features/article/ArticleMedia.vue`、`frontend/src/features/article/SimilarArticles.vue`
- Create: `frontend/src/pages/reader/ArticlePage.vue`
- Test: `frontend/tests/article.test.ts`

**Interfaces:**
- Consumes: `services.reading`、AppDialog、来源快照与滚动记忆。
- Produces: 文章正文、媒体降级、相似报道、打开事件及返回行为。

- [ ] **Step 1: 写失败的正文状态测试**

```ts
import { mount } from '@vue/test-utils'
import { expect, it } from 'vitest'
import ArticleBlocks from '../src/features/article/ArticleBlocks.vue'

it('distinguishes unavailable content from an empty article', () => {
  const wrapper = mount(ArticleBlocks, { props: { blocks: [], availability: 'removed', reason: '来源保留期限已结束' } })
  expect(wrapper.text()).toContain('正文暂不可展示')
  expect(wrapper.text()).toContain('来源保留期限已结束')
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pnpm test:unit -- article.test.ts`
Expected: FAIL，提示正文组件不存在。

- [ ] **Step 3: 实现正文、媒体与打开事件**

`ArticleBlocks`只使用文本插值渲染受控块，不使用`v-html`。`ArticleMedia`加载失败时发出`error`并由父组件切换为无图布局。`ArticlePage`先读取详情，再发送一次带固定`client_event_id`的`open`；事件失败显示独立提示，不清空正文。

返回逻辑保存来源路由和`window.scrollY`；返回列表后下一帧恢复滚动，直接访问文章时返回`/`。视频按钮只打开说明弹窗。辅助区展示材料范围与“个人整理和AI阅读将在后续阶段开放”，不展示虚构AI结论。

- [ ] **Step 4: 验证文章页**

Run: `pnpm test:unit -- article.test.ts && pnpm typecheck && pnpm build`
Expected: 正文状态、类型检查和构建PASS。

### Task 7: 浏览器视觉验收与完整质量门禁

**Files:**
- Create: `frontend/playwright.config.ts`、`frontend/tests/reader-flow.spec.ts`
- Modify: 仅根据实际浏览器证据调整本计划创建的样式和组件。

**Interfaces:**
- Consumes: Tasks 1—6完整应用。
- Produces: 桌面与手机核心流程证据及最终检查结果。

- [ ] **Step 1: 编写核心浏览器测试**

```ts
import { expect, test } from '@playwright/test'

test('home, article and return preserve the reading path', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: '今天，值得关注' })).toBeVisible()
  const firstTitle = page.locator('.lead-story h2').first()
  const title = await firstTitle.textContent()
  await firstTitle.click()
  await expect(page).toHaveURL(/\/articles\//)
  await expect(page.getByRole('heading', { name: title ?? '' })).toBeVisible()
  await page.getByRole('button', { name: '返回阅读列表' }).click()
  await expect(page).toHaveURL('/')
})

test('mobile layout has no horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await page.goto('/')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
})
```

- [ ] **Step 2: 启动开发服务器并实际检查**

Run: `pnpm dev --host 127.0.0.1`
Expected: `http://127.0.0.1:5173`可访问。用浏览器检查375、768、1280px的首页、发现和文章页，核对标题换行、留白、图像比例、正文行长、页签、弹窗焦点、控制台和网络请求；发现问题后先保存证据再修复。

- [ ] **Step 3: 运行全部自动验证**

Run: `pnpm typecheck && pnpm lint && pnpm format:check && pnpm test:unit && pnpm build && pnpm test:e2e`
Expected: 全部PASS，无未处理控制台错误；若环境缺少Playwright浏览器，安装项目测试浏览器后重跑，不跳过核心流程。

- [ ] **Step 4: 核对阶段边界**

确认真实模式没有mock成功回退，模拟标识持续可见，12篇虚构数据和推荐理由清楚可辨；确认没有修改原型脚本或声称后端、算法、AI和数据库已经验收。记录实际命令、浏览器检查结果和仍未覆盖的真实接入条件。
