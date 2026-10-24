<script setup lang="ts">
import { onMounted, ref } from "vue";
import type { HistoryItem } from "../../contracts/library";
import { services } from "../../services";
import { useReaderStore } from "../../stores/reader";

const reader = useReaderStore();
const items = ref<HistoryItem[]>([]);
const loading = ref(true);
const error = ref(false);
const notice = ref<string | null>(null);

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(new Date(value));
}

async function load() {
  loading.value = true;
  error.value = false;
  try {
    items.value = (await services.preferences.history()).items;
  } catch {
    error.value = true;
  } finally {
    loading.value = false;
  }
}

async function markUnread(item: HistoryItem) {
  notice.value = null;
  try {
    const state = await services.preferences.markUnread(
      item.article.article_id,
    );
    item.viewer_state = state.viewer_state;
    item.article.viewer_state = state.viewer_state;
  } catch {
    notice.value = "标为未读失败，历史记录没有改变。";
  }
}

function openArticle(articleId: string) {
  reader.rememberLibrarySource("/me/history", window.scrollY);
  reader.openLibraryArticle(articleId, "/me/history");
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">READING HISTORY</p>
        <h1>阅读历史</h1>
        <p>
          标为未读只改变当前阅读状态，不删除历史，也不会自动重新插入已经翻过的推荐页。
        </p>
      </div>
      <RouterLink class="ui-button" to="/me">返回我的</RouterLink>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取历史…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      <p>阅读历史暂时无法加载。</p>
      <button class="ui-button" type="button" @click="load">重试</button>
    </div>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>
    <p v-if="!loading && !error && !items.length" class="ui-empty">
      还没有阅读历史。
    </p>

    <div v-if="items.length" class="ui-list">
      <article
        v-for="item in items"
        :key="item.article.article_id"
        class="ui-list-item"
      >
        <div class="history-copy">
          <p class="ui-eyebrow">{{ item.article.topic?.label ?? "综合" }}</p>
          <h2>
            <RouterLink
              :to="{
                name: 'article',
                params: { articleId: item.article.article_id },
              }"
              @click="openArticle(item.article.article_id)"
            >
              {{ item.article.title }}
            </RouterLink>
          </h2>
          <p>{{ item.article.summary }}</p>
          <p class="ui-meta">
            <span>最近打开：{{ formatDate(item.last_opened_at) }}</span>
            <span>{{ item.viewer_state.is_read ? "已读" : "未读" }}</span>
            <span v-if="item.viewer_state.is_favorited">已收藏</span>
          </p>
        </div>
        <button
          v-if="item.viewer_state.is_read"
          class="ui-button"
          type="button"
          @click="markUnread(item)"
        >
          标为未读
        </button>
        <span v-else class="ui-badge">已标未读</span>
      </article>
    </div>
  </section>
</template>

<style scoped>
.history-copy {
  max-width: 760px;
}
.history-copy h2 {
  font-size: clamp(1.1rem, 2vw, 1.45rem);
}
.history-copy a {
  color: var(--color-ink);
  text-decoration: none;
}
.history-copy a:hover {
  color: var(--color-accent);
}
</style>
