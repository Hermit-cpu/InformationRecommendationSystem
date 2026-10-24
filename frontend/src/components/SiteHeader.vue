<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import AppDialog from "./AppDialog.vue";

const sections = [
  { code: "", label: "最新" },
  { code: "science", label: "科学" },
  { code: "technology", label: "科技" },
  { code: "culture", label: "文化" },
  { code: "climate", label: "气候" },
  { code: "cities", label: "城市" },
];

const route = useRoute();
const router = useRouter();
const searchQuery = ref("");
const personalDialogOpen = ref(false);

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
</script>

<template>
  <header class="site-header">
    <div class="site-header__utility reader-wrap">
      <div class="site-header__utility-group">
        <span class="simulation-label">模拟数据 · SIMULATION</span>
        <time class="site-header__edition-date" datetime="2026-10-24"
          >2026年10月24日 · 星期六</time
        >
      </div>
      <button
        class="site-header__personal"
        type="button"
        aria-haspopup="dialog"
        @click="personalDialogOpen = true"
      >
        个人阅读
      </button>
    </div>

    <div class="site-header__masthead reader-wrap">
      <RouterLink
        class="site-brand"
        to="/"
        aria-label="THE READER 新闻阅读首页"
      >
        <span class="site-brand__english">THE READER</span>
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
        <button type="submit" aria-label="搜索报道">搜索</button>
      </form>
    </div>

    <nav class="section-nav" aria-label="新闻栏目">
      <ul class="reader-wrap">
        <li v-for="section in sections" :key="section.code || 'latest'">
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
    </nav>

    <AppDialog
      :open="personalDialogOpen"
      title="个人阅读"
      @close="personalDialogOpen = false"
    >
      <p>个人收藏、笔记与兴趣设置将在后续阶段开放。</p>
    </AppDialog>
  </header>
</template>
