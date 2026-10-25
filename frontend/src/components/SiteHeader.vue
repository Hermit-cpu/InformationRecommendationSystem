<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Languages, Search } from "@lucide/vue";
import FeedTabs from "../features/feed/FeedTabs.vue";
import { isMockData } from "../services/data-mode";
import { useLanguageStore } from "../stores/language";
import { useReaderStore } from "../stores/reader";
import type { FeedKind } from "../stores/reader";

const sections = [
  { code: "", label: "最新" },
  { code: "world", label: "国际" },
  { code: "politics", label: "政治" },
  { code: "business", label: "财经" },
  { code: "technology", label: "科技 · AI" },
  { code: "science", label: "科学" },
  { code: "culture", label: "文化" },
  { code: "environment", label: "气候" },
  { code: "health", label: "健康" },
];

const route = useRoute();
const router = useRouter();
const language = useLanguageStore();
const reader = useReaderStore();
const searchQuery = ref("");
const editionDate = computed(() =>
  new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
    weekday: "long",
  }).format(new Date()),
);

const activeTopic = computed(() =>
  typeof route.query.topic === "string" ? route.query.topic : "",
);

// A section only earns a slot once the current feed actually carries a report for it.
const visibleSections = computed(() => {
  const covered = new Set(
    (reader.snapshot?.items ?? [])
      .map((item) => item.article.topic?.code)
      .filter((code): code is string => Boolean(code)),
  );
  if (!covered.size) return sections;
  return sections.filter(
    (section) =>
      !section.code ||
      covered.has(section.code) ||
      section.code === activeTopic.value,
  );
});

function submitSearch() {
  const query = searchQuery.value.trim();
  if (!query) return;

  const target = { path: "/discover", query: { q: query } };
  if (route.name === "discover") void router.replace(target);
  else void router.push(target);
}

function selectSection(code: string) {
  const query = { ...route.query };
  if (code) query.topic = code;
  else delete query.topic;

  if (route.name === "home") void router.replace({ query });
  else
    void router.push({
      path: "/",
      query: { ...(code ? { topic: code } : {}) },
    });
}

function selectFeed(kind: FeedKind) {
  void router.replace({
    query: { ...route.query, feed: kind === "world" ? "world" : "for-you" },
  });
}

function goBackToFeed() {
  void router.push(reader.articleSource?.fullPath ?? "/");
}
</script>

<template>
  <header class="site-header">
    <div class="site-header__utility reader-wrap">
      <div class="site-header__utility-group">
        <span class="simulation-label">{{
          isMockData ? "模拟数据 · SIMULATION" : "真实来源 · LIVE"
        }}</span>
        <button
          class="site-language-toggle"
          type="button"
          :aria-pressed="language.showTranslation"
          @click="language.toggle()"
        >
          <Languages :size="13" aria-hidden="true" />
          {{ language.showTranslation ? "中文" : "原文" }}
        </button>
        <time class="site-header__edition-date">{{ editionDate }}</time>
      </div>
      <nav class="site-header__account" aria-label="个人阅读导航">
        <RouterLink to="/favorites">收藏</RouterLink>
        <RouterLink to="/notes">笔记</RouterLink>
        <RouterLink to="/me">我的</RouterLink>
      </nav>
    </div>

    <div class="site-header__masthead reader-wrap">
      <RouterLink
        class="site-brand"
        to="/"
        aria-label="THE READER 新闻阅读首页"
      >
        <span class="site-brand__title">
          <span class="site-brand__english">THE READER</span>
          <span class="site-brand__tagline">从不同视角，阅读世界</span>
        </span>
        <span class="site-brand__chinese">新闻阅读 · 独立观察</span>
      </RouterLink>
      <form class="site-search" role="search" @submit.prevent="submitSearch">
        <label class="reader-sr-only" for="site-search-input"
          >搜索英文报道关键词</label
        >
        <input
          id="site-search-input"
          v-model="searchQuery"
          name="q"
          type="search"
          autocomplete="off"
          placeholder="Search English coverage"
        />
        <button type="submit" aria-label="搜索报道">
          <Search :size="16" aria-hidden="true" />
        </button>
      </form>
    </div>

    <nav class="section-nav" aria-label="新闻栏目">
      <div class="section-nav__inner reader-wrap">
        <ul class="section-nav__links">
          <li
            v-for="section in visibleSections"
            :key="section.code || 'latest'"
          >
            <button
              type="button"
              :aria-current="
                route.name === 'home' &&
                (route.query.topic ?? '') === section.code
                  ? 'true'
                  : undefined
              "
              @click="selectSection(section.code)"
            >
              {{ section.label }}
            </button>
          </li>
        </ul>
        <div
          v-if="route.name === 'home' || route.name === 'article'"
          class="section-nav__feed"
        >
          <template v-if="route.name === 'home'">
            <FeedTabs
              :model-value="reader.activeKind"
              @update:model-value="selectFeed"
            />
            <button
              v-if="reader.activeKind === 'personal' && reader.snapshot"
              class="section-nav__refresh"
              data-action="refresh"
              type="button"
              :disabled="reader.refreshing || reader.loading"
              @click="reader.refresh()"
            >
              {{ reader.refreshing ? "正在刷新…" : "刷新推荐" }}
            </button>
          </template>
          <button
            v-else
            class="section-nav__refresh"
            data-action="back"
            type="button"
            @click="goBackToFeed"
          >
            <span aria-hidden="true">←</span>&nbsp;返回阅读列表
          </button>
        </div>
      </div>
    </nav>
  </header>
</template>

<style scoped>
.site-brand__title {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 18px;
}
.site-brand__tagline {
  padding-bottom: 5px;
  color: var(--color-muted);
  font-size: 0.82rem;
  font-weight: 600;
  letter-spacing: 0.14em;
  white-space: nowrap;
}
@media (max-width: 640px) {
  .site-brand__title {
    display: block;
  }
  .site-brand__tagline {
    display: block;
    padding-bottom: 0;
    margin-top: 12px;
  }
}
.site-language-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: transparent;
  color: var(--color-muted);
  font: inherit;
  font-size: 0.72rem;
  letter-spacing: 0.04em;
  cursor: pointer;
}
.site-language-toggle[aria-pressed="true"] {
  border-color: var(--color-accent);
  color: var(--color-accent);
}
.section-nav__feed {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: 20px;
}
.section-nav__refresh {
  display: inline-flex;
  min-height: 36px;
  align-items: center;
  padding: 0 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-accent);
  font: inherit;
  font-size: 0.82rem;
  font-weight: 700;
  line-height: 1.2;
  white-space: nowrap;
  cursor: pointer;
}
.section-nav__refresh:hover:not(:disabled) {
  border-color: var(--color-accent);
  background: var(--color-info);
}
.section-nav__refresh:disabled {
  color: var(--color-muted);
  cursor: wait;
}
@media (max-width: 900px) {
  .section-nav__feed {
    justify-content: flex-end;
    padding-bottom: 10px;
  }
}
</style>
