<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import type { NoteListItem } from "../../contracts/library";
import { services } from "../../services";
import { useReaderStore } from "../../stores/reader";

const router = useRouter();
const reader = useReaderStore();
const notes = ref<NoteListItem[]>([]);
const query = ref("");
const loading = ref(true);
const error = ref(false);

async function load() {
  loading.value = true;
  error.value = false;
  try {
    notes.value = (await services.library.listNotes(query.value)).items;
  } catch {
    error.value = true;
  } finally {
    loading.value = false;
  }
}

function openNote(item: NoteListItem) {
  const path = "/notes";
  reader.rememberLibrarySource(path, window.scrollY);
  reader.openLibraryArticle(item.article.article_id, path);
  void router.push({
    name: "article",
    params: { articleId: item.article.article_id },
    query: { panel: "note" },
  });
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(new Date(value));
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">PERSONAL NOTES</p>
        <h1>个人笔记</h1>
        <p>
          笔记只属于当前账号，不把 AI
          生成内容自动标成用户观点。每篇文章保留一份可编辑笔记。
        </p>
      </div>
      <form class="notes-search" role="search" @submit.prevent="load">
        <label class="reader-sr-only" for="notes-query">搜索笔记或文章</label>
        <input
          id="notes-query"
          v-model="query"
          class="ui-input"
          type="search"
          placeholder="搜索笔记或文章"
        />
        <button class="ui-button" type="submit">查找</button>
      </form>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取笔记…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      <p>笔记暂时无法加载。</p>
      <button class="ui-button" type="button" @click="load">重试</button>
    </div>
    <p v-if="!loading && !error && !notes.length" class="ui-empty">
      还没有个人笔记。进入文章辅助区即可写下理解与疑问。
    </p>

    <div v-if="notes.length" class="ui-list">
      <article v-for="item in notes" :key="item.note.id" class="ui-list-item">
        <div class="note-copy">
          <p class="ui-eyebrow">
            {{ item.article.topic?.label ?? "综合" }} ·
            {{ formatDate(item.note.updated_at) }}
          </p>
          <h2>{{ item.article.title }}</h2>
          <p class="note-body">{{ item.note.body }}</p>
          <p class="ui-meta">
            <span>笔记 revision {{ item.note.revision }}</span
            ><span v-if="item.article.availability === 'withdrawn'"
              >内容已撤回，笔记仍可查看</span
            >
          </p>
        </div>
        <button class="ui-button" type="button" @click="openNote(item)">
          打开并编辑
        </button>
      </article>
    </div>
  </section>
</template>

<style scoped>
.notes-search {
  display: flex;
  width: min(100%, 420px);
  gap: 8px;
}
.note-copy {
  max-width: 760px;
}
.note-copy h2 {
  font-size: clamp(1.1rem, 2vw, 1.4rem);
}
.note-body {
  display: -webkit-box;
  margin-top: 8px;
  overflow: hidden;
  color: var(--color-ink) !important;
  font-family: var(--font-reading);
  font-size: 1rem !important;
  line-height: 1.7;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
}
@media (max-width: 620px) {
  .notes-search {
    width: 100%;
    flex-wrap: wrap;
  }
}
</style>
