<script setup lang="ts">
import type { ArticleCard } from "../../contracts/article";
import ArticleListItem from "../feed/ArticleCard.vue";

defineProps<{ articles: ArticleCard[] }>();
defineEmits<{ open: [articleId: string] }>();
</script>

<template>
  <section
    v-if="articles.length"
    class="similar-articles"
    aria-labelledby="similar-title"
  >
    <header>
      <p class="similar-articles__eyebrow">RELATED COVERAGE</p>
      <h2 id="similar-title">相似报道</h2>
      <p>独立报道，不代表已完成事件聚类或事实核查。</p>
    </header>
    <div class="similar-articles__list">
      <ArticleListItem
        v-for="article in articles"
        :key="article.article_id"
        :article="article"
        variant="catalog"
        @open="$emit('open', $event)"
      />
    </div>
  </section>
</template>

<style scoped>
.similar-articles {
  max-width: 760px;
  margin: clamp(42px, 5.5vw, 64px) auto 0;
  padding-top: 24px;
  border-top: 1px solid var(--color-line);
}
.similar-articles header {
  margin-bottom: 12px;
}
.similar-articles__eyebrow {
  margin-bottom: 8px;
  color: var(--color-accent);
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.15em;
}
.similar-articles h2 {
  margin-bottom: 8px;
  font-size: clamp(1.25rem, 1.6vw, 1.4rem);
}
.similar-articles header p:last-child {
  color: var(--color-muted);
  font-size: 0.8rem;
}
.similar-articles :deep(.article-card--catalog) {
  padding-block: 24px;
}
.similar-articles :deep(.article-card--catalog .article-card__title) {
  font-size: 1.18rem;
  line-height: 1.25;
}
.similar-articles :deep(.article-card--catalog .article-card__summary) {
  font-size: 0.9rem;
  line-height: 1.65;
}
</style>
