<script setup lang="ts">
import { onMounted, ref } from "vue";
import type { FeedbackItem } from "../../contracts/library";
import { services } from "../../services";

const items = ref<FeedbackItem[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);

async function load() {
  loading.value = true;
  error.value = null;
  try {
    items.value = (await services.preferences.getFeedback()).items;
  } catch {
    error.value = "负反馈记录暂时无法加载。";
  } finally {
    loading.value = false;
  }
}

async function undo(item: FeedbackItem) {
  notice.value = null;
  try {
    await services.preferences.removeFeedback(item.article.article_id);
    items.value = items.value.filter((entry) => entry !== item);
    notice.value =
      "已撤销该条“不感兴趣”。该文章不会自动变为未读或被插入已翻过的位置。";
  } catch {
    notice.value = "撤销失败，记录仍然保留。请稍后重试。";
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">FEEDBACK CONTROL</p>
        <h1>不感兴趣</h1>
        <p>
          这里只列出当前有效的负反馈。撤销只取消对应影响，不会改变已读、收藏或笔记。
        </p>
      </div>
      <RouterLink class="ui-button" to="/me">返回我的</RouterLink>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取负反馈…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      <p>{{ error }}</p>
      <button class="ui-button" type="button" @click="load">重试</button>
    </div>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>
    <p v-if="!loading && !error && !items.length" class="ui-empty">
      当前没有“不感兴趣”记录。
    </p>

    <div v-if="items.length" class="ui-list">
      <article
        v-for="item in items"
        :key="item.article.article_id"
        class="ui-list-item"
      >
        <div class="feedback-copy">
          <p class="ui-eyebrow">{{ item.article.topic?.label ?? "综合" }}</p>
          <h2>{{ item.article.title }}</h2>
          <p>{{ item.article.summary }}</p>
          <p class="ui-meta">
            <span>标记为不感兴趣</span
            ><span>{{
              item.article.sources.map((source) => source.name).join(" · ")
            }}</span>
          </p>
        </div>
        <button class="ui-button" type="button" @click="undo(item)">
          撤销
        </button>
      </article>
    </div>
  </section>
</template>

<style scoped>
.feedback-copy {
  max-width: 760px;
}
.feedback-copy h2 {
  font-size: clamp(1.1rem, 2vw, 1.4rem);
}
</style>
