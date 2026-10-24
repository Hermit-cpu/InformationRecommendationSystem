<script setup lang="ts">
import type { UUID } from "../../contracts/common";
import type { FeedItem } from "../../contracts/feed";
import type { FeedKind } from "../../stores/reader";
import ArticleCard from "./ArticleCard.vue";

defineProps<{ item: FeedItem; kind: FeedKind }>();
defineEmits<{ open: [articleId: UUID] }>();
</script>

<template>
  <ArticleCard
    :article="item.article"
    :rank="item.rank"
    :reasons="item.reasons"
    :kind="kind"
    variant="lead"
    @open="$emit('open', $event)"
  />
</template>
