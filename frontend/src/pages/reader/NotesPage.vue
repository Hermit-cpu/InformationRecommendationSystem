<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ArrowUpRight, NotebookPen, Search } from "@lucide/vue";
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
  <section class="ui-page notes-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">PERSONAL NOTES</p>
        <h1>个人笔记</h1>
        <p>自己的理解、疑问与判断变化。AI 内容不会被自动标成用户观点。</p>
      </div>
    </header>

    <div class="notes-toolbar">
      <div>
        <h2>阅读手记</h2>
        <p>{{ notes.length }} 篇有笔记的报道</p>
      </div>
      <form class="notes-search" role="search" @submit.prevent="load">
        <label class="reader-sr-only" for="notes-query">搜索笔记或文章</label>
        <input
          id="notes-query"
          v-model="query"
          type="search"
          placeholder="搜索笔记或文章"
        />
        <button type="submit" aria-label="查找笔记">
          <Search :size="16" aria-hidden="true" />
        </button>
      </form>
    </div>

    <p v-if="loading" class="ui-state" role="status">正在读取笔记…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      <p>笔记暂时无法加载。</p>
      <button class="ui-button" type="button" @click="load">重试</button>
    </div>
    <div v-if="!loading && !error && !notes.length" class="notes-empty">
      <NotebookPen :size="30" :stroke-width="1.3" aria-hidden="true" />
      <h2>还没有个人笔记</h2>
      <p>
        进入任意文章的“我的笔记”，写下理解或疑问。每篇报道只保留一份可持续编辑的笔记。
      </p>
      <RouterLink class="ui-button" to="/">从首页开始阅读</RouterLink>
    </div>

    <div v-if="notes.length" class="notes-grid">
      <article
        v-for="(item, index) in notes"
        :key="item.note.id"
        class="note-card"
      >
        <div class="note-card__top">
          <span class="note-card__index"
            >NOTE {{ String(index + 1).padStart(2, "0") }}</span
          >
          <span>{{ formatDate(item.note.updated_at) }}</span>
        </div>
        <p class="note-card__topic">
          {{ item.article.topic?.label ?? "综合" }}
          <span v-if="item.article.availability === 'withdrawn'"
            >· 内容已撤回</span
          >
        </p>
        <h2>{{ item.article.title }}</h2>
        <blockquote>{{ item.note.body }}</blockquote>
        <footer>
          <span>{{
            item.article.sources.map((source) => source.name).join(" · ")
          }}</span>
          <button type="button" @click="openNote(item)">
            打开并编辑 <ArrowUpRight :size="14" aria-hidden="true" />
          </button>
        </footer>
      </article>
    </div>
  </section>
</template>

<style scoped>
.notes-page {
  max-width: var(--reader-frame-max);
  margin-inline: auto;
}
.notes-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  justify-content: space-between;
  gap: 14px 24px;
  margin-bottom: 22px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--color-line);
}
.notes-toolbar h2 {
  margin: 0 0 2px;
  font-size: 1rem;
}
.notes-toolbar p {
  margin: 0;
  color: var(--color-muted);
  font-size: 0.68rem;
}
.notes-search {
  display: flex;
  width: min(100%, 292px);
  align-items: center;
  border-bottom: 1px solid var(--color-ink);
}
.notes-search input {
  min-width: 0;
  flex: 1;
  height: 36px;
  padding: 6px 2px;
  border: 0;
  background: transparent;
  font-size: 0.78rem;
}
.notes-search button {
  display: inline-grid;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  padding: 0;
  place-items: center;
  border: 0;
  background: transparent;
  color: var(--color-accent);
}
.notes-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-top: 1px solid var(--color-line);
  border-left: 1px solid var(--color-line);
}
.note-card {
  display: grid;
  min-width: 0;
  align-content: start;
  padding: clamp(20px, 2.5vw, 28px);
  border-right: 1px solid var(--color-line);
  border-bottom: 1px solid var(--color-line);
  background: var(--color-surface);
}
.note-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 20px;
  color: var(--color-muted);
  font-size: 0.64rem;
}
.note-card__index {
  color: var(--color-accent);
  font-weight: 750;
  letter-spacing: 0.13em;
}
.note-card__topic {
  margin-bottom: 7px;
  color: var(--color-accent);
  font-size: 0.65rem;
  font-weight: 750;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.note-card__topic span {
  color: var(--color-muted);
  font-weight: 500;
}
.note-card h2 {
  margin-bottom: 14px;
  font-size: clamp(1.05rem, 1.8vw, 1.35rem);
  line-height: 1.3;
  letter-spacing: -0.025em;
}
.note-card blockquote {
  display: -webkit-box;
  margin: 0 0 25px;
  overflow: hidden;
  color: var(--color-ink);
  font-family: var(--font-reading);
  font-size: 0.98rem;
  line-height: 1.7;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 4;
}
.note-card footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: auto;
  padding-top: 13px;
  border-top: 1px solid var(--color-line);
  color: var(--color-muted);
  font-size: 0.67rem;
}
.note-card footer button {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 0;
  border: 0;
  background: transparent;
  color: var(--color-accent);
  font-size: 0.73rem;
  font-weight: 700;
}
.notes-empty {
  display: grid;
  max-width: 560px;
  justify-items: start;
  padding: clamp(48px, 8vw, 92px) 0;
  color: var(--color-muted);
}
.notes-empty svg {
  margin-bottom: 18px;
  color: var(--color-accent);
}
.notes-empty h2 {
  margin-bottom: 10px;
  color: var(--color-ink);
  font-size: clamp(1.5rem, 3vw, 2.2rem);
  letter-spacing: -0.035em;
}
.notes-empty p {
  margin-bottom: 22px;
  font-size: 0.84rem;
  line-height: 1.7;
}
@media (max-width: 820px) {
  .notes-grid {
    grid-template-columns: 1fr;
  }
  .notes-search {
    width: 100%;
  }
  .note-card blockquote {
    -webkit-line-clamp: 5;
  }
}
</style>
