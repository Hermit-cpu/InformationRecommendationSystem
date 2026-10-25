<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { ArticleCard as ArticleCardData } from "../../contracts/article";
import type { RecommendationReason } from "../../contracts/feed";
import type { UUID } from "../../contracts/common";
import type { FeedKind } from "../../stores/reader";
import { useLanguageStore } from "../../stores/language";
import { isMockData } from "../../services/data-mode";

const props = withDefaults(
  defineProps<{
    article: ArticleCardData;
    rank?: number;
    reasons?: RecommendationReason[];
    kind?: FeedKind;
    variant?: "lead" | "secondary" | "brief" | "continuation" | "catalog";
  }>(),
  { variant: "continuation", reasons: () => [] },
);
const emit = defineEmits<{ open: [articleId: UUID] }>();
const language = useLanguageStore();
const article = computed(() => props.article);
const translationReady = computed(
  () =>
    language.showTranslation &&
    article.value.translation?.status === "ready" &&
    Boolean(article.value.translation.title),
);
const displayTitle = computed(() =>
  translationReady.value
    ? (article.value.translation?.title ?? article.value.title)
    : article.value.title,
);
const displaySummary = computed(() =>
  translationReady.value
    ? (article.value.translation?.summary ?? article.value.summary)
    : article.value.summary,
);
const imageFailed = ref(false);
watch(
  () => article.value.cover?.url,
  () => {
    imageFailed.value = false;
  },
);
const hasMedia = computed(() =>
  Boolean(
    article.value.cover?.url &&
    article.value.cover.availability === "available" &&
    !imageFailed.value,
  ),
);
const publicationDate = computed(() =>
  article.value.published_at
    ? new Intl.DateTimeFormat("zh-CN", {
        year: "numeric",
        month: "short",
        day: "numeric",
        timeZone: "UTC",
      }).format(new Date(article.value.published_at))
    : null,
);

function recordOpen(event: MouseEvent) {
  if (
    event.button !== 0 ||
    event.metaKey ||
    event.ctrlKey ||
    event.shiftKey ||
    event.altKey ||
    event.defaultPrevented
  )
    return;
  emit("open", article.value.article_id);
}
</script>

<template>
  <article
    class="article-card"
    :class="[
      `article-card--${variant}`,
      { 'article-card--with-media': hasMedia },
    ]"
    :data-rank="rank"
    :data-article-id="article.article_id"
  >
    <figure v-if="hasMedia && article.cover" class="article-card__media">
      <img
        :src="article.cover.url"
        :alt="article.cover.alt || displayTitle"
        :loading="variant === 'lead' ? 'eager' : 'lazy'"
        @error="imageFailed = true"
      />
      <figcaption v-if="article.cover.credit">
        {{ article.cover.credit }}
      </figcaption>
    </figure>
    <div class="article-card__body">
      <p class="article-card__topic">{{ article.topic?.label ?? "综合" }}</p>
      <h3 class="article-card__title">
        <RouterLink
          v-slot="{ href, navigate }"
          :to="{ name: 'article', params: { articleId: article.article_id } }"
          custom
        >
          <a
            :href="href"
            @click="
              recordOpen($event);
              navigate($event);
            "
            >{{ displayTitle }}</a
          >
        </RouterLink>
      </h3>
      <p v-if="displaySummary" class="article-card__summary">
        {{ displaySummary }}
      </p>
      <p v-if="translationReady" class="article-card__translation-note">
        机器翻译 · 原文为准
      </p>
      <p
        v-if="article.similarity !== undefined"
        class="article-card__similarity"
      >
        内容相似度 {{ Math.round(article.similarity * 100) }}% · 基于标题摘要
      </p>
      <p class="article-card__metadata">
        <span>{{
          article.sources.map((source) => source.name).join(" · ") ||
          "来源未提供"
        }}</span>
        <time v-if="article.published_at" :datetime="article.published_at">{{
          publicationDate
        }}</time>
        <span v-else>发布时间缺失</span>
        <span class="article-card__read">{{
          article.viewer_state.is_read ? "已读" : "未读"
        }}</span>
      </p>
      <p v-if="article.availability !== 'active'" class="article-card__notice">
        {{
          article.availability === "withdrawn" ? "内容已撤回" : "材料暂不可用"
        }}
      </p>
      <p
        v-if="article.cover && article.cover.availability !== 'available'"
        class="article-card__notice"
      >
        图片暂不可用
      </p>
      <p
        v-if="article.content_kind === 'video_link'"
        class="article-card__notice"
      >
        视频预留 · 本阶段不提供播放
      </p>
      <ul
        v-if="kind === 'personal' && reasons.length"
        class="article-card__reasons"
        aria-label="示例推荐理由"
      >
        <li v-for="(reason, index) in reasons" :key="`${reason.code}-${index}`">
          <span>{{ isMockData ? "示例理由" : "推荐理由" }}</span>
          {{ reason.message }}
        </li>
      </ul>
      <p v-else-if="kind === 'world'" class="article-card__curation">
        {{ isMockData ? "编辑精选 · 模拟要闻" : "编辑精选" }}
      </p>
    </div>
  </article>
</template>

<style scoped>
.article-card {
  min-width: 0;
  padding-bottom: 26px;
  font-family: var(--font-ui);
}
.article-card__media {
  margin: 0 0 22px;
}
.article-card__media img {
  width: 100%;
  aspect-ratio: 16 / 10;
  object-fit: cover;
  border-radius: var(--radius-sm);
}
.article-card__media figcaption {
  margin-top: 6px;
  color: var(--color-muted);
  font-size: 0.75rem;
}
.article-card__topic {
  margin-bottom: 12px;
  color: var(--color-accent);
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.1em;
}
.article-card__title {
  margin-bottom: 16px;
  font-size: clamp(1.3rem, 1.8vw, 1.7rem);
  font-weight: 750;
  letter-spacing: -0.035em;
  line-height: 1.2;
  overflow-wrap: anywhere;
}
.article-card__title a {
  color: var(--color-ink);
  text-decoration: none;
}
.article-card__title a:hover {
  color: var(--color-accent);
  text-decoration: underline;
  text-decoration-thickness: 1px;
}
.article-card__translation-note,
.article-card__similarity {
  margin: -6px 0 14px;
  color: var(--color-muted);
  font-size: 0.72rem;
  letter-spacing: 0.04em;
}
.article-card__summary {
  margin-bottom: 20px;
  color: var(--color-muted);
  font-size: 0.95rem;
  line-height: 1.7;
  overflow-wrap: anywhere;
}
.article-card__metadata {
  display: flex;
  flex-wrap: wrap;
  gap: 5px 12px;
  margin-bottom: 12px;
  color: var(--color-muted);
  font-size: 0.78rem;
}
.article-card__read {
  color: var(--color-ink);
}
.article-card__reasons {
  padding: 0;
  margin: 0;
  list-style: none;
  color: var(--color-muted);
  font-size: 0.78rem;
}
.article-card__reasons li + li {
  margin-top: 6px;
}
.article-card__reasons span {
  margin-right: 6px;
  color: var(--color-accent);
  font-weight: 600;
}
.article-card__curation,
.article-card__notice {
  margin-bottom: 8px;
  color: var(--color-muted);
  font-size: 0.78rem;
}
.article-card--lead .article-card__title {
  font-size: clamp(2.15rem, 3.4vw, 3.6rem);
  font-weight: 800;
  letter-spacing: -0.045em;
  line-height: 1.08;
}
.article-card--lead .article-card__summary {
  font-size: 1.06rem;
  line-height: 1.75;
}
.article-card--brief .article-card__title {
  font-size: 1.15rem;
  letter-spacing: -0.02em;
}
.article-card--brief .article-card__media img {
  aspect-ratio: 2 / 1;
}
.article-card--brief .article-card__summary {
  font-size: 0.9rem;
}
.article-card--catalog {
  padding-block: 30px;
  border-top: 1px solid var(--color-line);
}
.article-card--catalog.article-card--with-media {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(160px, 26%);
  gap: 32px;
  align-items: start;
}
.article-card--catalog .article-card__body {
  grid-column: 1;
  grid-row: 1;
  min-width: 0;
  max-width: 70ch;
}
.article-card--catalog .article-card__media {
  grid-column: 2;
  grid-row: 1;
  margin: 0;
}
.article-card--catalog .article-card__summary {
  max-width: 70ch;
}
.article-card--catalog .article-card__metadata {
  overflow-wrap: anywhere;
}
@media (max-width: 640px) {
  .article-card--catalog.article-card--with-media {
    grid-template-columns: minmax(0, 1fr);
    gap: 20px;
  }
  .article-card--catalog .article-card__media {
    grid-column: 1;
    grid-row: 2;
  }
  .article-card--secondary .article-card__title {
    font-size: 1.15rem;
  }
  .article-card--secondary .article-card__summary {
    font-size: 0.92rem;
  }
  .article-card--lead .article-card__title {
    font-size: clamp(2rem, 8.5vw, 3rem);
  }
}
</style>
