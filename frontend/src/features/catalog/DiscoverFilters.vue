<script setup lang="ts">
import { ref, watch } from "vue";
import type { SourceSummary, Topic } from "../../contracts/article";
import type { CatalogCriteria } from "../../stores/reader";

const props = defineProps<{
  modelValue: CatalogCriteria;
  topics: Topic[];
  sources: SourceSummary[];
}>();
const emit = defineEmits<{
  "update:modelValue": [criteria: CatalogCriteria];
}>();
const query = ref(props.modelValue.q);
watch(
  () => props.modelValue.q,
  (value) => {
    query.value = value;
  },
);

function update(change: Partial<CatalogCriteria>) {
  const next = { ...props.modelValue, ...change };
  if (!next.q.trim()) next.sort = "latest";
  emit("update:modelValue", next);
}

function search(event?: Event) {
  if (event instanceof InputEvent && event.isComposing) return;
  update({ q: query.value.trim() });
}

function selected(event: Event): string {
  return (event.target as HTMLSelectElement).value;
}
</script>

<template>
  <form
    class="discover-filters"
    role="search"
    aria-label="发现资讯筛选"
    @submit.prevent="search()"
  >
    <div class="discover-filters__search">
      <label for="discover-q">英文关键词</label>
      <div class="discover-filters__search-control">
        <input
          id="discover-q"
          v-model="query"
          name="q"
          type="search"
          autocomplete="off"
          placeholder="Search English coverage"
          @input="search"
          @compositionend="search"
        />
        <button type="submit">搜索</button>
      </div>
    </div>
    <div class="discover-filters__selects">
      <div>
        <label for="discover-topic">主题</label>
        <select
          id="discover-topic"
          name="topic"
          :value="modelValue.topic ?? ''"
          @change="update({ topic: selected($event) || undefined })"
        >
          <option value="">全部主题</option>
          <option
            v-if="
              modelValue.topic &&
              !topics.some((topic) => topic.code === modelValue.topic)
            "
            :value="modelValue.topic"
          >
            当前主题：{{ modelValue.topic }}
          </option>
          <option v-for="topic in topics" :key="topic.code" :value="topic.code">
            {{ topic.label }}
          </option>
        </select>
      </div>
      <div>
        <label for="discover-source">来源</label>
        <select
          id="discover-source"
          name="source"
          :value="modelValue.source_id ?? ''"
          @change="update({ source_id: selected($event) || undefined })"
        >
          <option value="">全部来源</option>
          <option
            v-if="
              modelValue.source_id &&
              !sources.some((source) => source.id === modelValue.source_id)
            "
            :value="modelValue.source_id"
          >
            当前来源：{{ modelValue.source_id }}
          </option>
          <option v-for="source in sources" :key="source.id" :value="source.id">
            {{ source.name }}
          </option>
        </select>
      </div>
      <div>
        <label for="discover-kind">形式</label>
        <select
          id="discover-kind"
          name="kind"
          :value="modelValue.content_kind ?? ''"
          @change="
            update({
              content_kind:
                (selected($event) as CatalogCriteria['content_kind']) ||
                undefined,
            })
          "
        >
          <option value="">全部形式</option>
          <option value="text_article">文字报道</option>
          <option value="image_article">图文报道</option>
          <option value="video_link">视频预留</option>
        </select>
      </div>
      <div>
        <label for="discover-sort">排序</label>
        <select
          id="discover-sort"
          name="sort"
          :value="modelValue.sort"
          @change="
            update({ sort: selected($event) as CatalogCriteria['sort'] })
          "
        >
          <option value="latest">最新发布</option>
          <option value="relevance" :disabled="!modelValue.q.trim()">
            相关度
          </option>
        </select>
      </div>
    </div>
  </form>
</template>

<style scoped>
.discover-filters {
  display: grid;
  gap: 24px;
  padding-block: 26px 32px;
  border-top: 1px solid var(--color-line);
}
.discover-filters label {
  display: block;
  margin-bottom: 9px;
  color: var(--color-ink);
  font-size: 0.82rem;
  font-weight: 700;
}
.discover-filters__search {
  max-width: 720px;
  width: 100%;
}
.discover-filters__search-control {
  display: flex;
  gap: 10px;
}
.discover-filters__selects {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}
.discover-filters__selects > div,
.discover-filters__search-control input {
  min-width: 0;
}
.discover-filters input,
.discover-filters select {
  width: 100%;
  min-height: 44px;
  padding: 10px 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-ink);
  font: inherit;
  font-size: 0.9rem;
}
.discover-filters button {
  flex-shrink: 0;
  min-height: 44px;
  padding: 10px 22px;
  border: 1px solid var(--color-accent);
  border-radius: var(--radius-sm);
  background: var(--color-accent);
  color: var(--color-surface);
  font-weight: 700;
}
@media (max-width: 768px) {
  .discover-filters__selects {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 420px) {
  .discover-filters__selects {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
