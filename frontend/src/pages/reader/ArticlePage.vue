<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { NotebookPen, Sparkles } from "@lucide/vue";
import type {
  ArticleCard,
  ArticleDetail,
  ContentVersion,
} from "../../contracts/article";
import type { UUID } from "../../contracts/common";
import AppDialog from "../../components/AppDialog.vue";
import ArticleBlocks from "../../features/article/ArticleBlocks.vue";
import ArticleChat from "../../features/article/ArticleChat.vue";
import ArticleMedia from "../../features/article/ArticleMedia.vue";
import ArticleNoteDialog from "../../features/article/ArticleNoteDialog.vue";
import ArticlePersonalActions from "../../features/article/ArticlePersonalActions.vue";
import SimilarArticles from "../../features/article/SimilarArticles.vue";
import { services } from "../../services";
import { useReaderStore } from "../../stores/reader";
import { useLanguageStore } from "../../stores/language";

const route = useRoute();
const router = useRouter();
const reader = useReaderStore();
const language = useLanguageStore();
const article = ref<ArticleDetail | null>(null);
const loading = ref(false);
const detailError = ref(false);
const similar = ref<ArticleCard[]>([]);
const similarError = ref(false);
const openNotice = ref<string | null>(null);
const mediaFailed = ref(false);
const videoDialogOpen = ref(false);
const assistantOpen = ref(false);
const noteOpen = ref(false);
let requestSerial = 0;

const articleId = computed(() => String(route.params.articleId ?? ""));
const translationReady = computed(
  () =>
    language.showTranslation &&
    article.value?.translation?.status === "ready" &&
    Boolean(article.value.translation.title),
);
const displayTitle = computed(() =>
  translationReady.value
    ? (article.value?.translation?.title ?? article.value?.title ?? "")
    : (article.value?.title ?? ""),
);
const displaySummary = computed(() =>
  translationReady.value
    ? (article.value?.translation?.summary ?? article.value?.summary)
    : article.value?.summary,
);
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
      if (isCurrent()) {
        openNotice.value = "阅读状态暂时无法记录，正文仍可正常阅读。";
      }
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
    assistantOpen.value = false;
    noteOpen.value = false;
    void load();
  },
  { immediate: true },
);

function syncPanel(panel: string | null) {
  const query = { ...route.query };
  if (panel) query.panel = panel;
  else delete query.panel;
  void router.replace({ query });
}

function setAssistantOpen(open: boolean) {
  assistantOpen.value = open;
  if (open) {
    noteOpen.value = false;
    syncPanel("analysis");
  } else if (route.query.panel !== "note") {
    syncPanel(null);
  }
}

function setNoteOpen(open: boolean) {
  noteOpen.value = open;
  if (open) {
    assistantOpen.value = false;
    syncPanel("note");
  } else if (route.query.panel === "note") {
    syncPanel(null);
  }
}

watch(
  () => route.query.panel,
  (value) => {
    if (value === "note") {
      noteOpen.value = true;
      assistantOpen.value = false;
    } else if (typeof value === "string" && value) {
      assistantOpen.value = true;
      noteOpen.value = false;
    }
  },
  { immediate: true },
);

function goBack() {
  void router.push(source.value?.fullPath ?? "/");
}

function openSimilar(nextId: UUID) {
  assistantOpen.value = false;
  noteOpen.value = false;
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
        <h1 id="article-title">{{ displayTitle }}</h1>
        <p v-if="displaySummary" class="article-header__summary">
          {{ displaySummary }}
        </p>
        <p v-if="translationReady" class="article-header__translation">
          机器翻译 · 原文为准
        </p>
        <p
          v-else-if="
            language.showTranslation && article.translation?.status === 'failed'
          "
          class="article-header__translation"
        >
          中文翻译暂不可用，当前显示英文原文。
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
        <ArticlePersonalActions :article="article" />
        <div class="article-tools">
          <button
            type="button"
            data-action="open-ai"
            @click="setAssistantOpen(true)"
          >
            <Sparkles :size="15" aria-hidden="true" />
            AI 阅读助手
          </button>
          <button
            type="button"
            data-action="open-note"
            @click="setNoteOpen(true)"
          >
            <NotebookPen :size="15" aria-hidden="true" />
            我的笔记
          </button>
        </div>
      </header>

      <ArticleMedia
        v-if="article.cover?.availability === 'available' && !mediaFailed"
        :cover="article.cover"
        @error="mediaFailed = true"
      />

      <main class="article-main">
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

      <button
        v-if="!assistantOpen"
        class="article-ai-fab"
        type="button"
        aria-label="打开 AI 阅读助手"
        @click="setAssistantOpen(true)"
      >
        <Sparkles :size="18" aria-hidden="true" />
        <span>AI 阅读助手</span>
      </button>

      <ArticleChat
        :article="article"
        :open="assistantOpen"
        @update:open="setAssistantOpen"
      />

      <ArticleNoteDialog
        :article="article"
        :open="noteOpen"
        @update:open="setNoteOpen"
      />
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
  padding-block: clamp(24px, 3vw, 40px) clamp(54px, 7vw, 90px);
}
.article-back {
  margin-bottom: clamp(20px, 3vw, 32px);
  padding: 6px 0;
  border: 0;
  background: transparent;
  color: var(--color-accent);
  font-size: 0.82rem;
  font-weight: 700;
}
.article-header {
  max-width: 920px;
  margin-inline: auto;
  text-align: center;
}
.article-header__eyebrow {
  margin-bottom: 15px;
  color: var(--color-accent);
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.13em;
  text-transform: uppercase;
}
.article-header h1 {
  margin-bottom: 18px;
  font-size: clamp(2rem, 4.5vw, 3.55rem);
  line-height: 1.08;
  letter-spacing: -0.045em;
  text-wrap: balance;
}
.article-header__summary {
  max-width: 740px;
  margin: 0 auto 18px;
  color: var(--color-muted);
  font-size: clamp(0.98rem, 1.3vw, 1.12rem);
  line-height: 1.65;
}
.article-header__translation {
  margin: -10px auto 16px;
  color: var(--color-muted);
  font-size: 0.74rem;
  letter-spacing: 0.04em;
  text-align: center;
}
.article-header__meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px 14px;
  margin-bottom: 16px;
  color: var(--color-muted);
  font-size: 0.76rem;
}
.article-tools {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-bottom: 26px;
  padding-top: 12px;
  border-top: 1px solid var(--color-line);
}
.article-tools button {
  display: inline-flex;
  min-height: 34px;
  align-items: center;
  gap: 5px;
  padding: 6px 11px;
  border: 1px solid var(--color-line);
  border-radius: 4px;
  background: var(--color-surface);
  color: var(--color-ink);
  font-size: 0.74rem;
  font-weight: 650;
}
.article-tools button:hover {
  border-color: var(--color-accent);
  color: var(--color-accent);
}
.article-header + :deep(.article-media) {
  max-width: 1040px;
  margin-inline: auto;
  margin-top: 20px;
}
.article-main {
  min-width: 0;
  max-width: 780px;
  margin: clamp(30px, 4vw, 46px) auto 0;
}
.article-action {
  margin-top: 16px;
  min-height: var(--control-height);
  padding: 7px 14px;
  border: 1px solid var(--color-accent);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-accent);
  font-size: 0.82rem;
  font-weight: 650;
}
.article-state {
  margin: 14px 0;
  padding: 13px 16px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-ink);
  font-size: 0.84rem;
}
.article-state p {
  margin: 0;
}
.article-state button {
  margin-top: 10px;
  min-height: var(--control-height);
  padding: 7px 14px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-accent);
  font-weight: 650;
}
.article-sources {
  margin-top: 34px;
  padding-top: 20px;
  border-top: 1px solid var(--color-line);
}
.article-sources h2 {
  margin-bottom: 10px;
  font-size: 0.96rem;
}
.article-sources ul {
  padding-left: 18px;
  color: var(--color-accent);
  font-size: 0.84rem;
}
.article-sources li + li {
  margin-top: 7px;
}
.article-ai-fab {
  position: fixed;
  z-index: 30;
  right: 24px;
  bottom: 24px;
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border: 1px solid rgb(255 255 255 / 38%);
  border-radius: 999px;
  background: var(--color-ink);
  box-shadow: 0 12px 34px rgb(7 22 32 / 28%);
  color: var(--color-surface);
  font-size: 0.78rem;
  font-weight: 700;
}
.article-ai-fab:hover {
  background: var(--color-accent);
}
@media (max-width: 640px) {
  .article-header {
    text-align: left;
  }
  .article-header__meta,
  .article-tools {
    justify-content: flex-start;
  }
  .article-ai-fab {
    right: 16px;
    bottom: 16px;
    width: 46px;
    height: 46px;
    padding: 0;
    justify-content: center;
  }
  .article-ai-fab span {
    display: none;
  }
}
</style>
