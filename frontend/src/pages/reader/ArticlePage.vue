<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import type {
  ArticleCard,
  ArticleDetail,
  ContentVersion,
} from "../../contracts/article";
import type { UUID } from "../../contracts/common";
import AppDialog from "../../components/AppDialog.vue";
import ArticleBlocks from "../../features/article/ArticleBlocks.vue";
import ArticleMedia from "../../features/article/ArticleMedia.vue";
import SimilarArticles from "../../features/article/SimilarArticles.vue";
import { services } from "../../services";
import { useReaderStore } from "../../stores/reader";

const route = useRoute();
const router = useRouter();
const reader = useReaderStore();
const article = ref<ArticleDetail | null>(null);
const loading = ref(false);
const detailError = ref(false);
const similar = ref<ArticleCard[]>([]);
const similarError = ref(false);
const openNotice = ref<string | null>(null);
const mediaFailed = ref(false);
const videoDialogOpen = ref(false);
const activePane = ref<"content" | "aside">("content");
let requestSerial = 0;

const articleId = computed(() => String(route.params.articleId ?? ""));
const source = computed(() => reader.articleSource);
const sourceNames = computed(
  () =>
    new Map(article.value?.sources.map((item) => [item.id, item.name]) ?? []),
);

function versionReason(version: ContentVersion | undefined): string | null {
  if (!version) return "来源未提供可展示的正文版本。";
  if (version.availability === "expired") return "来源保留期限已结束。";
  if (version.availability === "removed") return "内容已从来源撤回。";
  if (version.availability === "unavailable") return "当前材料暂不可查看。";
  return null;
}

const displayVersion = computed(() => {
  const versions = article.value?.content_versions ?? [];
  return (
    versions.find((version) => version.availability === "available") ??
    versions[0]
  );
});
const contentReason = computed(() => versionReason(displayVersion.value));
const publishedAt = computed(() =>
  article.value?.published_at
    ? new Intl.DateTimeFormat("zh-CN", {
        dateStyle: "long",
        timeZone: "UTC",
      }).format(new Date(article.value.published_at))
    : null,
);

function safeOriginalUrl(value: string): string | null {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:"
      ? url.href
      : null;
  } catch {
    return null;
  }
}

async function load() {
  const id = articleId.value;
  const serial = ++requestSerial;
  const isCurrent = () => serial === requestSerial;
  loading.value = true;
  detailError.value = false;
  similarError.value = false;
  openNotice.value = null;
  mediaFailed.value = false;
  article.value = null;
  similar.value = [];
  try {
    const result = await services.reading.detail(id);
    if (!isCurrent()) return;
    article.value = result;
    void services.reading
      .similar(id)
      .then((items) => {
        if (isCurrent()) similar.value = items;
      })
      .catch(() => {
        if (isCurrent()) similarError.value = true;
      });
    try {
      await services.reading.open(id, source.value?.snapshotId ?? null);
    } catch {
      if (isCurrent())
        openNotice.value = "阅读状态暂时无法记录，正文仍可正常阅读。";
    }
  } catch {
    if (isCurrent()) detailError.value = true;
  } finally {
    if (isCurrent()) loading.value = false;
  }
}

watch(
  articleId,
  () => {
    void load();
  },
  { immediate: true },
);

function goBack() {
  void router.push(source.value?.fullPath ?? "/");
}

function openSimilar(nextId: UUID) {
  void router.push({ name: "article", params: { articleId: nextId } });
}
</script>

<template>
  <article class="article-workspace" aria-labelledby="article-title">
    <button
      class="article-back"
      data-action="back"
      type="button"
      @click="goBack"
    >
      <span aria-hidden="true">←</span> 返回阅读列表
    </button>

    <p v-if="loading" class="article-state" role="status">正在加载文章…</p>
    <div
      v-if="detailError"
      class="article-state article-state--error"
      role="alert"
    >
      <p>文章暂时无法加载</p>
      <button data-action="retry-detail" type="button" @click="load">
        重试
      </button>
    </div>

    <template v-if="article">
      <header class="article-header">
        <p class="article-header__eyebrow">
          {{ article.topic?.label ?? "综合" }} ·
          {{
            article.content_kind === "video_link"
              ? "视频预留"
              : article.content_kind === "image_article"
                ? "图文报道"
                : "文字报道"
          }}
        </p>
        <h1 id="article-title">{{ article.title }}</h1>
        <p v-if="article.summary" class="article-header__summary">
          {{ article.summary }}
        </p>
        <div class="article-header__meta">
          <span v-if="article.author">{{ article.author }}</span>
          <span>{{
            article.sources.map((item) => item.name).join(" · ")
          }}</span>
          <time v-if="article.published_at" :datetime="article.published_at">{{
            publishedAt
          }}</time>
          <span v-else>发布时间缺失</span>
          <span v-if="article.availability !== 'active'">{{
            article.availability === "withdrawn" ? "内容已撤回" : "材料暂不可用"
          }}</span>
        </div>
      </header>

      <ArticleMedia
        v-if="article.cover?.availability === 'available' && !mediaFailed"
        :cover="article.cover"
        @error="mediaFailed = true"
      />

      <div class="reader-workspace article-body-grid" :data-pane="activePane">
        <div class="article-pane-tabs" role="tablist" aria-label="文章阅读区域">
          <button
            id="article-tab-content"
            type="button"
            role="tab"
            :aria-selected="activePane === 'content'"
            aria-controls="article-pane-content"
            @click="activePane = 'content'"
          >
            阅读正文
          </button>
          <button
            id="article-tab-aside"
            type="button"
            role="tab"
            :aria-selected="activePane === 'aside'"
            aria-controls="article-pane-aside"
            @click="activePane = 'aside'"
          >
            阅读辅助
          </button>
        </div>
        <main id="article-pane-content" class="article-main">
          <ArticleBlocks
            v-if="displayVersion"
            :blocks="displayVersion.blocks"
            :availability="displayVersion.availability"
            :reason="contentReason"
          />
          <ArticleBlocks
            v-else
            :blocks="[]"
            availability="unavailable"
            :reason="contentReason"
          />

          <button
            v-if="article.content_kind === 'video_link'"
            class="article-action"
            data-action="video-info"
            type="button"
            @click="videoDialogOpen = true"
          >
            查看视频说明
          </button>

          <p
            v-if="openNotice"
            class="article-state article-state--notice"
            role="alert"
          >
            {{ openNotice }}
          </p>

          <section
            v-if="article.original_links.length"
            class="article-sources"
            aria-labelledby="source-title"
          >
            <h2 id="source-title">原始来源</h2>
            <ul>
              <li
                v-for="link in article.original_links"
                :key="`${link.source_id}-${link.url}`"
              >
                <a
                  v-if="safeOriginalUrl(link.url)"
                  :href="safeOriginalUrl(link.url)!"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {{ sourceNames.get(link.source_id) ?? "原始报道" }}
                </a>
                <span v-else>链接因安全原因不可打开</span>
              </li>
            </ul>
          </section>

          <p v-if="similarError" class="article-state" role="status">
            相似报道暂时无法加载，正文不受影响。
          </p>
          <SimilarArticles v-else :articles="similar" @open="openSimilar" />
        </main>

        <aside
          id="article-pane-aside"
          class="article-aside"
          aria-label="阅读辅助"
        >
          <p class="article-aside__eyebrow">READING NOTES</p>
          <h2>关于这篇报道</h2>
          <dl>
            <div>
              <dt>材料范围</dt>
              <dd>
                {{
                  displayVersion?.scope === "full"
                    ? "完整正文"
                    : displayVersion?.scope === "partial"
                      ? "部分正文"
                      : "仅摘要"
                }}
              </dd>
            </div>
            <div>
              <dt>正文版本</dt>
              <dd>
                {{
                  displayVersion
                    ? displayVersion.availability === "available"
                      ? "可展示"
                      : "不可展示"
                    : "未提供"
                }}
              </dd>
            </div>
            <div>
              <dt>相似报道</dt>
              <dd>独立报道，不作事件聚类或事实核查承诺</dd>
            </div>
          </dl>
          <p>个人整理和AI阅读将在后续阶段开放。本页不生成或展示虚构解读。</p>
        </aside>
      </div>
    </template>

    <AppDialog
      :open="videoDialogOpen"
      title="视频尚未支持"
      @close="videoDialogOpen = false"
    >
      <p>当前仅展示视频报道的预留信息。本阶段不提供播放或视频理解。</p>
    </AppDialog>
  </article>
</template>

<style scoped>
.article-workspace {
  max-width: var(--content-max);
  margin-inline: auto;
  padding-block: clamp(28px, 4vw, 50px) clamp(54px, 7vw, 90px);
}
.article-back {
  margin-bottom: clamp(24px, 4vw, 42px);
  padding: 8px 0;
  border: 0;
  background: transparent;
  color: var(--color-accent);
  font-weight: 700;
}
.article-header {
  max-width: 920px;
  margin-inline: auto;
  text-align: center;
}
.article-header__eyebrow {
  margin-bottom: 18px;
  color: var(--color-accent);
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}
.article-header h1 {
  margin-bottom: 24px;
  font-size: clamp(2.1rem, 5vw, 4rem);
  line-height: 1.08;
  letter-spacing: -0.045em;
  text-wrap: balance;
}
.article-header__summary {
  max-width: 740px;
  margin: 0 auto 22px;
  color: var(--color-muted);
  font-size: clamp(1rem, 1.4vw, 1.16rem);
  line-height: 1.7;
}
.article-header__meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 7px 16px;
  margin-bottom: 34px;
  color: var(--color-muted);
  font-size: 0.8rem;
}
.article-header + :deep(.article-media) {
  max-width: 1040px;
  margin-inline: auto;
  margin-top: 26px;
}
.article-body-grid {
  margin-top: clamp(34px, 5vw, 58px);
}
.article-main {
  min-width: 0;
  max-width: 72ch;
}
.article-action {
  margin-top: 18px;
  min-height: 44px;
  padding: 10px 20px;
  border: 1px solid var(--color-accent);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-accent);
  font-weight: 700;
}
.article-state {
  margin: 16px 0;
  padding: 16px 20px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-ink);
  font-size: 0.9rem;
}
.article-state p {
  margin: 0;
}
.article-state button {
  margin-top: 12px;
  min-height: 44px;
  padding: 9px 18px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-accent);
  font-weight: 700;
}
.article-sources {
  margin-top: 40px;
  padding-top: 22px;
  border-top: 1px solid var(--color-line);
}
.article-sources h2 {
  margin-bottom: 12px;
  font-size: 1rem;
}
.article-sources ul {
  padding-left: 18px;
  color: var(--color-accent);
  font-size: 0.88rem;
}
.article-sources li + li {
  margin-top: 7px;
}
.article-aside {
  align-self: start;
  padding-left: 24px;
  border-left: 1px solid var(--color-line);
}
.article-aside__eyebrow {
  margin-bottom: 9px;
  color: var(--color-accent);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.14em;
}
.article-aside h2 {
  margin-bottom: 20px;
  font-size: 1.15rem;
}
.article-aside dl {
  margin-bottom: 22px;
}
.article-aside dl div + div {
  margin-top: 16px;
}
.article-aside dt {
  margin-bottom: 4px;
  color: var(--color-muted);
  font-size: 0.72rem;
  letter-spacing: 0.05em;
}
.article-aside dd {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.55;
}
.article-aside > p:last-child {
  padding: 14px 16px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-info);
  color: var(--color-muted);
  font-size: 0.78rem;
  line-height: 1.65;
}
.article-pane-tabs {
  display: none;
}
@media (max-width: 900px) {
  .article-body-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .article-aside {
    padding: 24px 0 0;
    border-top: 1px solid var(--color-line);
    border-left: 0;
  }
}
@media (max-width: 640px) {
  .article-header {
    text-align: left;
  }
  .article-header__meta {
    justify-content: flex-start;
  }
  .article-pane-tabs {
    display: flex;
    grid-column: 1;
    gap: 26px;
    margin-bottom: 28px;
    border-bottom: 1px solid var(--color-line);
  }
  .article-pane-tabs button {
    min-height: 44px;
    padding: 8px 0 12px;
    border: 0;
    border-bottom: 2px solid transparent;
    background: transparent;
    color: var(--color-muted);
    font-weight: 700;
  }
  .article-pane-tabs button[aria-selected="true"] {
    border-bottom-color: var(--color-accent);
    color: var(--color-accent);
  }
  .article-main,
  .article-aside {
    display: none;
  }
  .article-body-grid[data-pane="content"] .article-main,
  .article-body-grid[data-pane="aside"] .article-aside {
    display: block;
  }
}
</style>
