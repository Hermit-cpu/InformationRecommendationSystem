<script setup lang="ts">
import { computed, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import type { UUID } from "../../contracts/common";
import ArticleCard from "../../features/feed/ArticleCard.vue";
import FeedTabs from "../../features/feed/FeedTabs.vue";
import LeadStory from "../../features/feed/LeadStory.vue";
import { useReaderStore } from "../../stores/reader";
import type { FeedKind } from "../../stores/reader";

const route = useRoute();
const router = useRouter();
const reader = useReaderStore();

// 文案按数据来源区分：mock 模式明确标注模拟，真实模式如实描述规则基线
const isMockData = import.meta.env.VITE_DATA_MODE === "mock";
const editionNote = computed(() =>
  reader.activeKind === "personal"
    ? isMockData
      ? "一份有序的阅读提案。模拟推荐示例。"
      : "一份有序的阅读提案。按当前算法配置生成。"
    : isMockData
      ? "编辑精选的模拟报道，不代表客观的全球重要性排序。"
      : "按时间自动生成并叠加管理员精选，不代表客观重要性排序。",
);
const needsFirstSnapshot = computed(
  () =>
    reader.activeKind === "personal" &&
    !reader.snapshot &&
    !reader.loading &&
    !reader.refreshing,
);

watch(
  () => route.fullPath,
  (path, previousPath) => {
    if (route.name !== "home") return;
    if (previousPath) reader.rememberScroll(window.scrollY);
    void reader.setView(
      route.query.feed === "world" ? "world" : "personal",
      typeof route.query.topic === "string" && route.query.topic
        ? route.query.topic
        : null,
      path,
    );
  },
  { immediate: true },
);

onBeforeRouteLeave(() => {
  reader.rememberScroll(window.scrollY);
});

const lead = computed(() =>
  reader.visibleItems.find((item) => item.rank === 1),
);
const secondary = computed(() =>
  reader.visibleItems.filter((item) => item.rank >= 2 && item.rank <= 3),
);
const briefs = computed(() =>
  reader.visibleItems.filter((item) => item.rank >= 4 && item.rank <= 6),
);
const continuation = computed(() =>
  reader.visibleItems.filter((item) => item.rank > 6),
);
const topicLabel = computed(
  () => reader.visibleItems[0]?.article.topic?.label ?? reader.topic,
);

function selectFeed(kind: FeedKind) {
  void router.replace({
    query: { ...route.query, feed: kind === "world" ? "world" : "for-you" },
  });
}

function openArticle(articleId: UUID) {
  reader.rememberScroll(window.scrollY);
  reader.openArticle(articleId);
}
</script>

<template>
  <div class="home-feed">
    <section
      id="home-feed-panel"
      role="tabpanel"
      :aria-labelledby="`feed-tab-${reader.activeKind}`"
      tabindex="0"
    >
      <header class="edition-heading">
        <div class="edition-heading__copy">
          <p class="edition-heading__eyebrow">
            {{
              reader.activeKind === "personal"
                ? "YOUR READING EDITION"
                : "THE WORLD BRIEFING"
            }}
          </p>
          <h1 v-if="reader.activeKind === 'personal'">为你的下一次发现</h1>
          <h1 v-else class="reader-sr-only">全球要闻</h1>
          <p class="edition-heading__note">{{ editionNote }}</p>
          <p v-if="reader.topic" class="edition-heading__filter">
            当前栏目：{{ topicLabel }} · 保留原快照顺序
          </p>
        </div>
        <div class="edition-heading__actions">
          <FeedTabs
            :model-value="reader.activeKind"
            @update:model-value="selectFeed"
          />
          <button
            v-if="reader.activeKind === 'personal' && reader.snapshot"
            class="feed-button"
            data-action="refresh"
            type="button"
            :disabled="reader.refreshing || reader.loading"
            @click="reader.refresh()"
          >
            {{ reader.refreshing ? "正在刷新…" : "刷新推荐" }}
          </button>
        </div>
      </header>

      <p
        v-if="reader.loading || reader.refreshing || reader.loadingMore"
        class="feed-state"
        role="status"
      >
        {{
          reader.refreshing
            ? "正在刷新，当前名单保持不变…"
            : reader.loadingMore
              ? "正在载入当前快照的后续资讯…"
              : "正在载入资讯…"
        }}
      </p>
      <div v-if="needsFirstSnapshot" class="feed-state" role="status">
        <p>还没有你的推荐名单：设置兴趣后生成，或直接按最新资讯生成。</p>
        <button
          class="feed-button"
          data-action="first-refresh"
          type="button"
          :disabled="reader.refreshing || reader.loading"
          @click="reader.refresh()"
        >
          生成我的推荐
        </button>
      </div>
      <div
        v-if="reader.error || reader.expired"
        class="feed-state feed-state--error"
        role="alert"
      >
        <p>{{ reader.error || "当前快照已过期，请重新读取资讯" }}</p>
        <button
          class="feed-button"
          data-action="retry"
          type="button"
          :disabled="reader.busy"
          @click="reader.retry()"
        >
          {{ reader.expired ? "重新读取资讯" : "重试" }}
        </button>
      </div>
      <div
        v-if="reader.loading && !reader.snapshot"
        class="feed-skeleton reader-lead-grid"
        aria-hidden="true"
      >
        <div />
        <div />
        <div />
      </div>

      <template v-if="reader.snapshot">
        <p
          v-if="reader.snapshot.unread_exhausted"
          class="feed-state"
          role="status"
        >
          暂无更多未读资讯；保留当前名单，不回填已读报道。
        </p>
        <ul
          v-if="reader.snapshot.warnings.length"
          class="feed-warnings"
          aria-label="信息流提示"
        >
          <li
            v-for="(warning, index) in reader.snapshot.warnings"
            :key="`${warning.code}-${index}`"
          >
            {{ warning.message }}
          </li>
        </ul>
        <p v-if="!reader.visibleItems.length" class="feed-empty" role="status">
          {{
            reader.topic
              ? "当前已载入的资讯中暂无此栏目报道。"
              : "当前快照暂无可展示的资讯。"
          }}
          <span v-if="reader.snapshot.has_more">可继续加载当前快照。</span>
        </p>

        <div
          v-if="lead || secondary.length || briefs.length"
          class="reader-lead-grid feed-front"
          :class="{ 'feed-front--filtered': reader.topic }"
        >
          <section v-if="lead" aria-label="主报道">
            <h2 class="feed-section-title">主报道 <span>THE LEAD</span></h2>
            <LeadStory :item="lead" @open="openArticle" />
          </section>
          <section v-if="secondary.length" aria-label="次要报道">
            <h2 class="feed-section-title">次要报道 <span>IN FOCUS</span></h2>
            <div class="reader-secondary">
              <ArticleCard
                v-for="item in secondary"
                :key="item.article.article_id"
                :article="item.article"
                :rank="item.rank"
                variant="secondary"
                @open="openArticle"
              />
            </div>
          </section>
          <section v-if="briefs.length" class="reader-briefs" aria-label="短讯">
            <h2 class="feed-section-title">短讯 <span>BRIEFING</span></h2>
            <ArticleCard
              v-for="item in briefs"
              :key="item.article.article_id"
              :article="item.article"
              :rank="item.rank"
              variant="brief"
              @open="openArticle"
            />
          </section>
        </div>

        <section
          v-if="continuation.length"
          class="feed-continuation"
          aria-label="继续阅读"
        >
          <h2 class="feed-section-title">
            继续阅读 <span>MORE TO EXPLORE</span>
          </h2>
          <div class="feed-continuation__grid">
            <ArticleCard
              v-for="item in continuation"
              :key="item.article.article_id"
              :article="item.article"
              :rank="item.rank"
              @open="openArticle"
            />
          </div>
        </section>
        <footer class="feed-pagination" aria-label="信息流分页">
          <p>
            已载入 {{ reader.loadedPages }} 页 ·
            {{ reader.snapshot.items.length }} 篇资讯
          </p>
          <button
            v-if="reader.snapshot.has_more && !reader.expired"
            class="feed-button"
            data-action="load-more"
            type="button"
            :disabled="reader.busy"
            @click="reader.loadMore()"
          >
            {{ reader.loadingMore ? "正在载入…" : "继续加载" }}
          </button>
          <p
            v-else-if="!reader.snapshot.has_more && !reader.expired"
            role="status"
          >
            已展示当前快照的全部资讯
          </p>
        </footer>
      </template>
    </section>
  </div>
</template>

<style scoped>
.edition-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  padding-block: clamp(18px, 2.6vw, 30px);
}
.edition-heading__copy {
  min-width: 0;
}
.edition-heading__actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 18px;
}
.edition-heading__eyebrow {
  margin-bottom: 14px;
  color: var(--color-accent);
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.16em;
}
.edition-heading h1 {
  margin-bottom: 10px;
  font-size: clamp(1.45rem, 2.2vw, 1.9rem);
  font-weight: 750;
  letter-spacing: -0.035em;
}
.edition-heading__note,
.edition-heading__filter {
  margin: 0;
  color: var(--color-muted);
  font-size: 0.88rem;
}
.edition-heading__filter {
  margin-top: 10px;
  color: var(--color-accent);
}
.feed-button {
  flex-shrink: 0;
  min-height: 44px;
  padding: 10px 18px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-accent);
  font-size: 0.85rem;
  font-weight: 700;
}
.feed-button:hover:not(:disabled) {
  border-color: var(--color-accent);
  background: var(--color-info);
}
.feed-button:disabled {
  color: var(--color-muted);
  cursor: wait;
}
.feed-state {
  margin-bottom: 28px;
  padding: 18px 22px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-ink);
  font-size: 0.9rem;
}
.feed-state--error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.feed-state--error p {
  margin: 0;
}
.feed-warnings {
  margin-block: 0 28px;
  padding-left: 22px;
  color: var(--color-muted);
  font-size: 0.9rem;
}
.feed-empty {
  padding-block: 48px;
  color: var(--color-muted);
}
.feed-front > section {
  min-width: 0;
}
.feed-section-title {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px 12px;
  margin-bottom: 25px;
  padding-block: 16px;
  border-top: 1px solid var(--color-line);
  font-size: 0.88rem;
  font-weight: 750;
}
.feed-section-title span {
  color: var(--color-muted);
  font-size: 0.65rem;
  font-weight: 500;
  letter-spacing: 0.12em;
}
.reader-secondary > .article-card + .article-card,
.reader-briefs > .article-card + .article-card {
  padding-top: 26px;
  border-top: 1px solid var(--color-line);
}
.feed-front--filtered {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr));
}
.feed-continuation {
  margin-top: 40px;
}
.feed-continuation__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 32px;
}
.feed-continuation__grid > .article-card {
  border-bottom: 1px solid var(--color-line);
}
.feed-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 16px 24px;
  margin-top: 36px;
  padding-top: 28px;
  border-top: 1px solid var(--color-line);
  color: var(--color-muted);
  font-size: 0.85rem;
}
.feed-pagination p {
  margin: 0;
}
.feed-skeleton > div {
  min-height: 280px;
  border-top: 1px solid var(--color-line);
  background: var(--color-info);
}
@media (max-width: 900px) {
  .feed-continuation__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 640px) {
  .edition-heading {
    align-items: flex-start;
    flex-direction: column;
    gap: 14px;
  }
  .edition-heading__actions {
    justify-content: flex-start;
    width: 100%;
  }
  .feed-state--error {
    align-items: flex-start;
    flex-direction: column;
  }
  .feed-front--filtered,
  .feed-continuation__grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .reader-secondary > .article-card + .article-card {
    padding-top: 0;
    border-top: 0;
  }
  .feed-skeleton > div:not(:first-child) {
    min-height: 130px;
  }
}
</style>
