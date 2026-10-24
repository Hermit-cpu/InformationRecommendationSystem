<script setup lang="ts">
import { ref } from "vue";
import type { Cover } from "../../contracts/article";

defineProps<{ cover: Cover }>();
defineEmits<{ error: [] }>();
const failed = ref(false);
</script>

<template>
  <figure v-if="!failed" class="article-media">
    <img
      :src="cover.url"
      :alt="cover.alt"
      @error="
        failed = true;
        $emit('error');
      "
    />
    <figcaption v-if="cover.credit">{{ cover.credit }}</figcaption>
  </figure>
</template>

<style scoped>
.article-media {
  margin: 0 0 clamp(28px, 4vw, 44px);
}
.article-media img {
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-radius: var(--radius-sm);
}
.article-media figcaption {
  margin-top: 8px;
  color: var(--color-muted);
  font-family: var(--font-ui);
  font-size: 0.76rem;
}
</style>
