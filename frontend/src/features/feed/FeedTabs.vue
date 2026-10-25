<script setup lang="ts">
import type { FeedKind } from "../../stores/reader";

defineProps<{ modelValue: FeedKind }>();
const emit = defineEmits<{ "update:modelValue": [kind: FeedKind] }>();
const tabs: { kind: FeedKind; label: string }[] = [
  { kind: "personal", label: "为你推荐" },
  { kind: "world", label: "全球要闻" },
];

function moveFocus(event: KeyboardEvent, index: number) {
  let target: number;
  if (event.key === "ArrowRight") target = (index + 1) % tabs.length;
  else if (event.key === "ArrowLeft")
    target = (index + tabs.length - 1) % tabs.length;
  else if (event.key === "Home") target = 0;
  else if (event.key === "End") target = tabs.length - 1;
  else return;
  event.preventDefault();
  const buttons = (
    event.currentTarget as HTMLElement
  ).parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]');
  buttons?.[target]?.focus();
  emit("update:modelValue", tabs[target].kind);
}
</script>

<template>
  <div class="feed-tabs" role="tablist" aria-label="首页信息流">
    <button
      v-for="(tab, index) in tabs"
      :id="`feed-tab-${tab.kind}`"
      :key="tab.kind"
      type="button"
      role="tab"
      :aria-selected="modelValue === tab.kind"
      aria-controls="home-feed-panel"
      :tabindex="modelValue === tab.kind ? 0 : -1"
      @click="emit('update:modelValue', tab.kind)"
      @keydown="moveFocus($event, index)"
    >
      {{ tab.label }}
    </button>
  </div>
</template>

<style scoped>
.feed-tabs {
  display: flex;
  justify-content: flex-end;
  gap: clamp(20px, 3vw, 34px);
}
.feed-tabs button {
  min-height: 38px;
  padding: 4px 0 8px;
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--color-muted);
  font-size: 0.92rem;
  font-weight: 700;
}
.feed-tabs button[aria-selected="true"] {
  border-bottom-color: var(--color-accent);
  color: var(--color-accent);
}
.feed-tabs button:hover {
  color: var(--color-ink);
}
</style>
