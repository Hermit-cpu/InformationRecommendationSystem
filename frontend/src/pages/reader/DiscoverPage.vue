<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import type {
  ArticleCard as ArticleCardData,
  SourceSummary,
  Topic,
} from "../../contracts/article";
import type { UUID } from "../../contracts/common";
import DiscoverFilters from "../../features/catalog/DiscoverFilters.vue";
import { RequestSequence } from "../../features/catalog/request-sequence";
import ArticleCard from "../../features/feed/ArticleCard.vue";
import { services } from "../../services";
import { useReaderStore } from "../../stores/reader";
import type { CatalogCriteria } from "../../stores/reader";

const route = useRoute();
const router = useRouter();
const reader = useReaderStore();
const sequence = new RequestSequence();
const optionSequence = new RequestSequence();
const topics = ref<Topic[]>([]);
const sources = ref<SourceSummary[]>([]);
const optionsLoading = ref(false);
const optionsError = ref(false);
const pending = ref<"replace" | "append" | null>(null);
const error = ref<string | null>(null);
const failedOperation = ref<"replace" | "append">("replace");
const result = computed(() => reader.catalog?.result);

function routeCriteria(): CatalogCriteria {
  const text = (value: unknown) =>
    typeof value === "string" ? value.trim() : "";
  const q = text(route.query.q);
  const kind = text(route.query.kind);
  return {
    q,
    ...(text(route.query.topic) ? { topic: text(route.query.topic) } : {}),
    ...(text(route.query.source)
      ? { source_id: text(route.query.source) }
      : {}),
    ...(["text_article", "image_article", "video_link"].includes(kind)
      ? { content_kind: kind as ArticleCardData["content_kind"] }
      : {}),
    sort: q && route.query.sort === "relevance" ? "relevance" : "latest",
    limit: 6,
  };
}

function changeCriteria(criteria: CatalogCriteria) {
  void router.replace({
    query: {
      ...route.query,
      q: criteria.q.trim() || undefined,
      topic: criteria.topic || undefined,
      source: criteria.source_id || undefined,
      kind: criteria.content_kind || undefined,
      sort: criteria.q.trim() ? criteria.sort : "latest",
      cursor: undefined,
    },
  });
}

async function request(operation: "replace" | "append") {
  const memory = reader.catalog;
  if (!memory || pending.value) return;
  const previous = memory.result;
  const cursor = operation === "append" ? previous?.next_cursor : undefined;
  if (operation === "append" && (!previous?.has_more || !cursor)) return;
  const serial = sequence.next();
  const isCurrent = () =>
    sequence.isCurrent(serial) && route.name === "discover";
  pending.value = operation;
  try {
    const response = await services.catalog.list({
      ...memory.params,
      ...(cursor ? { cursor } : {}),
    });
    if (!isCurrent()) return;
    memory.result =
      operation === "append" && previous
        ? { ...response, items: [...previous.items, ...response.items] }
        : response;
    memory.loadedPages = operation === "append" ? memory.loadedPages + 1 : 1;
    error.value = null;
  } catch {
    if (!isCurrent()) return;
    error.value = "资讯暂时无法加载";
    failedOperation.value = operation;
  } finally {
    if (isCurrent()) pending.value = null;
  }
}

async function loadOptions() {
  if (optionsLoading.value) return;
  const serial = optionSequence.next();
  optionsLoading.value = true;
  try {
    const [topicOptions, sourceOptions] = await Promise.all([
      services.catalog.topics(),
      services.catalog.sources(),
    ]);
    if (!optionSequence.isCurrent(serial) || route.name !== "discover") return;
    topics.value = topicOptions;
    sources.value = sourceOptions;
    optionsError.value = false;
  } catch {
    if (optionSequence.isCurrent(serial) && route.name === "discover")
      optionsError.value = true;
  } finally {
    if (optionSequence.isCurrent(serial)) optionsLoading.value = false;
  }
}

function freezeRequests() {
  sequence.next();
  pending.value = null;
}

watch(
  () => route.fullPath,
  (path) => {
    if (route.name !== "discover") return;
    const params = routeCriteria();
    // Canonicalize unsupported combinations without adding same-page history.
    if (
      (route.query.sort !== undefined && route.query.sort !== params.sort) ||
      (route.query.kind !== undefined &&
        route.query.kind !== params.content_kind)
    ) {
      void router.replace({
        query: {
          ...route.query,
          sort: params.sort,
          kind: params.content_kind,
          cursor: undefined,
        },
      });
      return;
    }
    if (
      !reader.catalog ||
      JSON.stringify(reader.catalog.params) !== JSON.stringify(params)
    ) {
      freezeRequests();
      error.value = null;
      reader.catalog = {
        fullPath: path,
        params,
        result: null,
        loadedPages: 0,
        scrollY: 0,
      };
    } else {
      reader.catalog.fullPath = path;
    }
    if (!reader.catalog.result && !pending.value) void request("replace");
  },
  { immediate: true },
);

void loadOptions();

function openArticle(articleId: UUID) {
  freezeRequests();
  reader.rememberCatalogScroll(window.scrollY);
  reader.openCatalogArticle(articleId);
}

onBeforeRouteLeave(() => {
  freezeRequests();
  optionSequence.next();
  reader.rememberCatalogScroll(window.scrollY);
});
onBeforeUnmount(() => {
  freezeRequests();
  optionSequence.next();
});
</script>

<template>
  <div class="discover-page">
    <header class="discover-heading">
      <p class="discover-heading__eyebrow">EXPLORE THE COVERAGE</p>
      <h1>发现报道</h1>
      <p>从一个关键词出发，找到值得深入阅读的资讯。</p>
    </header>
    <DiscoverFilters
      :model-value="reader.catalog?.params ?? routeCriteria()"
      :topics="topics"
      :sources="sources"
      @update:model-value="changeCriteria"
    />
    <p v-if="optionsLoading" class="discover-note" role="status">
      正在加载筛选选项…
    </p>
    <div
      v-if="optionsError"
      class="discover-state"
      role="alert"
      data-testid="options-error"
    >
      <p>筛选选项暂时无法加载，已选条件保持不变</p>
      <button
        class="discover-button"
        data-action="retry-options"
        type="button"
        :disabled="optionsLoading"
        @click="loadOptions"
      >
        重试筛选选项
      </button>
    </div>

    <section
      aria-labelledby="discover-results-title"
      :aria-busy="pending !== null"
    >
      <header class="discover-results-heading">
        <h2 id="discover-results-title">
          阅读线索 <span>THE READING LIST</span>
        </h2>
        <p data-testid="loaded-count" role="status">
          已加载 {{ result?.items.length ?? 0 }} 篇资讯
        </p>
      </header>
      <p
        v-if="pending"
        class="discover-state"
        data-testid="catalog-loading"
        role="status"
      >
        {{ pending === "append" ? "正在加载更多资讯…" : "正在查找资讯…" }}
      </p>
      <div v-if="error" class="discover-state" role="alert">
        <p>{{ error }}</p>
        <button
          class="discover-button"
          data-action="retry"
          type="button"
          :disabled="pending !== null"
          @click="request(failedOperation)"
        >
          重试
        </button>
      </div>
      <div
        v-if="pending && !result"
        class="discover-skeleton"
        aria-hidden="true"
      >
        <div />
        <div />
        <div />
      </div>
      <p
        v-if="result && !result.items.length && !pending && !error"
        class="discover-empty"
        data-testid="empty-results"
        role="status"
      >
        没有找到符合条件的资讯
      </p>
      <div class="discover-list">
        <ArticleCard
          v-for="article in result?.items ?? []"
          :key="article.article_id"
          :article="article"
          variant="catalog"
          @open="openArticle"
        />
      </div>
      <footer
        v-if="result"
        class="discover-pagination"
        aria-label="发现资讯分页"
      >
        <button
          v-if="result.has_more"
          class="discover-button"
          data-action="load-more"
          type="button"
          :disabled="pending !== null"
          @click="request('append')"
        >
          {{ pending === "append" ? "正在加载…" : "加载更多" }}
        </button>
        <p v-else-if="result.items.length" role="status">
          已展示当前查询的全部资讯
        </p>
      </footer>
    </section>
  </div>
</template>

<style scoped>
.discover-page {
  max-width: var(--reader-frame-max);
  margin-inline: auto;
  min-width: 0;
}
.discover-heading {
  padding-block: clamp(32px, 5vw, 60px) 32px;
}
.discover-heading__eyebrow {
  margin-bottom: 16px;
  color: var(--color-accent);
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.16em;
}
.discover-heading h1 {
  margin-bottom: 16px;
  font-size: clamp(2rem, 4vw, 3.2rem);
  letter-spacing: -0.04em;
  line-height: 1.15;
}
.discover-heading > p:last-child,
.discover-note {
  color: var(--color-muted);
  font-size: 0.9rem;
}
.discover-results-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px 24px;
  padding-block: 28px 22px;
}
.discover-results-heading h2 {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 12px;
  margin: 0;
  font-size: 1rem;
}
.discover-results-heading h2 span {
  color: var(--color-muted);
  font-size: 0.65rem;
  font-weight: 500;
  letter-spacing: 0.1em;
}
.discover-results-heading p,
.discover-pagination {
  margin: 0;
  color: var(--color-muted);
  font-size: 0.85rem;
}
.discover-state {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
  padding: 18px 22px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  font-size: 0.9rem;
}
.discover-state p {
  margin: 0;
}
.discover-button {
  min-height: 44px;
  padding: 10px 20px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-accent);
  font-weight: 700;
}
.discover-button:hover:not(:disabled) {
  border-color: var(--color-accent);
  background: var(--color-info);
}
.discover-button:disabled {
  color: var(--color-muted);
  cursor: wait;
}
.discover-empty {
  padding-block: 48px;
  border-top: 1px solid var(--color-line);
  color: var(--color-muted);
}
.discover-pagination {
  padding-block: 28px;
  border-top: 1px solid var(--color-line);
  text-align: center;
}
.discover-skeleton > div {
  height: 140px;
  margin-bottom: 24px;
  border-top: 1px solid var(--color-line);
  background: var(--color-info);
}
</style>
