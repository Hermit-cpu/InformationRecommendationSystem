<script setup lang="ts">
import type { ContentVersion, TextBlock } from "../../contracts/article";

defineProps<{
  blocks: TextBlock[];
  availability: ContentVersion["availability"];
  reason?: string | null;
}>();
</script>

<template>
  <div class="article-blocks">
    <div
      v-if="availability !== 'available'"
      class="article-blocks__unavailable"
      role="status"
    >
      <p class="article-blocks__label">正文暂不可展示</p>
      <p>{{ reason || "当前版本的正文不可用，文章元数据和摘要仍保留。" }}</p>
    </div>
    <p v-else-if="!blocks.length" class="article-blocks__empty" role="status">
      正文内容为空，未提供可展示的文本块。
    </p>
    <template v-else>
      <template v-for="block in blocks" :key="block.block_id">
        <h2 v-if="block.kind === 'heading'" class="article-blocks__heading">
          {{ block.text }}
        </h2>
        <p
          v-else-if="block.kind === 'paragraph'"
          class="article-blocks__paragraph"
        >
          {{ block.text }}
        </p>
        <p v-else class="article-blocks__caption">{{ block.text }}</p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.article-blocks {
  font-family: var(--font-reading);
  font-size: clamp(1.02rem, 1.05vw, 1.1rem);
  line-height: 1.85;
  color: var(--color-ink);
}
.article-blocks__paragraph {
  margin: 0 0 1.45em;
}
.article-blocks__heading {
  margin: 2.2em 0 0.8em;
  font-family: var(--font-ui);
  font-size: clamp(1.25rem, 1.7vw, 1.5rem);
  line-height: 1.3;
  letter-spacing: -0.025em;
}
.article-blocks__caption {
  margin: 1.5em 0;
  padding-left: 16px;
  border-left: 2px solid var(--color-accent);
  color: var(--color-muted);
  font-family: var(--font-ui);
  font-size: 0.86rem;
  line-height: 1.6;
}
.article-blocks__unavailable,
.article-blocks__empty {
  padding: 24px 26px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  font-family: var(--font-ui);
  font-size: 0.94rem;
  line-height: 1.7;
}
.article-blocks__unavailable p {
  margin: 0;
}
.article-blocks__label {
  margin-bottom: 8px !important;
  font-weight: 750;
}
</style>
