<script setup lang="ts">
import type { UUID } from "../../contracts/common";
import type { FeedItem } from "../../contracts/feed";
import ArticleCard from "./ArticleCard.vue";

defineProps<{ item: FeedItem }>();
defineEmits<{ open: [articleId: UUID] }>();
</script>

<template>
  <ArticleCard
    :article="item.article"
    :rank="item.rank"
    variant="lead"
    @open="$emit('open', $event)"
  />
</template>
