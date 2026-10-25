<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { NotebookPen, Sparkles, Star, ThumbsDown } from "@lucide/vue";
import AppDialog from "../../components/AppDialog.vue";
import type { ArticleDetail } from "../../contracts/article";
import type {
  ArticlePersonalState,
  Favorite,
  FavoriteGroup,
} from "../../contracts/library";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";
import { useReaderStore } from "../../stores/reader";

const props = withDefaults(
  defineProps<{ article: ArticleDetail; assistantOpen?: boolean }>(),
  { assistantOpen: false },
);
const emit = defineEmits<{ "open-ai": []; "open-note": [] }>();
const reader = useReaderStore();
const state = ref<ArticlePersonalState | null>(null);
const groups = ref<FavoriteGroup[]>([]);
const favorite = ref<Favorite | null>(null);
const groupIds = ref<string[]>([]);
const groupDialog = ref(false);
const busy = ref(false);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

let noticeTimer: ReturnType<typeof setTimeout> | null = null;
watch(notice, (value) => {
  if (noticeTimer) clearTimeout(noticeTimer);
  if (value) {
    noticeTimer = setTimeout(() => {
      notice.value = null;
      noticeTimer = null;
    }, 4000);
  }
});
onBeforeUnmount(() => {
  if (noticeTimer) clearTimeout(noticeTimer);
});

async function load() {
  try {
    const [personal, groupList, favorites] = await Promise.all([
      services.library.getArticleState(props.article.article_id),
      services.library.listGroups(),
      services.library.listFavorites({ q: props.article.title }),
    ]);
    state.value = personal;
    groups.value = groupList;
    favorite.value =
      favorites.items.find(
        (item) => item.article.article_id === props.article.article_id,
      ) ?? null;
    groupIds.value = [...(favorite.value?.group_ids ?? [])];
  } catch {
    error.value = "个人操作暂时不可用。正文阅读不受影响。";
  }
}

async function toggleFavorite() {
  if (!state.value || busy.value) return;
  busy.value = true;
  error.value = null;
  notice.value = null;
  try {
    if (state.value.viewer_state.is_favorited) {
      await services.library.removeFavorite(props.article.article_id);
      state.value.viewer_state.is_favorited = false;
      favorite.value = null;
      groupIds.value = [];
      notice.value = "已取消收藏；笔记、已读和历史保留。";
    } else {
      favorite.value = await services.library.addFavorite(
        props.article.article_id,
      );
      state.value.viewer_state.is_favorited = true;
      groupIds.value = [...favorite.value.group_ids];
      notice.value = "已收藏。可按需加入多个分组。";
    }
  } catch (cause) {
    error.value = messageOf(cause, "收藏操作失败，请重试。");
  } finally {
    busy.value = false;
  }
}

function openGroups() {
  if (!favorite.value) return;
  groupIds.value = [...favorite.value.group_ids];
  groupDialog.value = true;
}

function toggleGroup(groupId: string) {
  groupIds.value = groupIds.value.includes(groupId)
    ? groupIds.value.filter((item) => item !== groupId)
    : [...groupIds.value, groupId];
}

async function saveGroups() {
  if (!favorite.value || busy.value) return;
  busy.value = true;
  error.value = null;
  try {
    favorite.value = await services.library.setFavoriteGroups(
      props.article.article_id,
      groupIds.value,
      favorite.value.etag,
    );
    groups.value = await services.library.listGroups();
    groupDialog.value = false;
    notice.value = "收藏分组已保存；收藏仍只有一条记录。";
  } catch (cause) {
    error.value = messageOf(cause, "分组保存失败；请重新加载后比较。");
  } finally {
    busy.value = false;
  }
}

async function toggleFeedback() {
  if (!state.value || busy.value) return;
  busy.value = true;
  error.value = null;
  notice.value = null;
  const disliked = state.value.viewer_state.is_disliked;
  try {
    state.value = disliked
      ? await services.preferences.removeFeedback(props.article.article_id)
      : await services.preferences.setFeedback(props.article.article_id);
    if (!disliked) {
      reader.hideFromFeeds(props.article.article_id);
    }
    notice.value = disliked
      ? "已撤销“不感兴趣”；已读状态不变，也不会插回当前信息流。"
      : "已标记“不感兴趣”；已从当前缓存的推荐与要闻中隐藏，搜索、收藏和历史仍可找到。";
  } catch (cause) {
    error.value = messageOf(cause, "反馈操作失败。");
  } finally {
    busy.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="article-rail">
    <p v-if="notice" class="article-rail__message" role="status">
      {{ notice }}
    </p>
    <p
      v-if="error"
      class="article-rail__message article-rail__message--error"
      role="alert"
    >
      {{ error }}
    </p>
    <div class="article-rail__actions" role="toolbar" aria-label="文章操作">
      <button
        v-if="state"
        class="article-rail__button"
        type="button"
        data-action="toggle-favorite"
        :disabled="busy"
        :aria-label="state.viewer_state.is_favorited ? '取消收藏' : '收藏'"
        @click="toggleFavorite"
      >
        <Star :size="16" aria-hidden="true" />
        <span>{{ state.viewer_state.is_favorited ? "已收藏" : "收藏" }}</span>
      </button>
      <button
        v-if="state?.viewer_state.is_favorited"
        class="article-rail__button article-rail__button--quiet"
        type="button"
        data-action="manage-groups"
        aria-label="管理收藏分组"
        @click="openGroups"
      >
        <span>管理分组</span>
      </button>
      <button
        v-if="state"
        class="article-rail__button"
        type="button"
        data-action="toggle-dislike"
        :disabled="busy"
        :aria-label="
          state.viewer_state.is_disliked ? '撤销不感兴趣' : '不感兴趣'
        "
        @click="toggleFeedback"
      >
        <ThumbsDown :size="16" aria-hidden="true" />
        <span>{{
          state.viewer_state.is_disliked ? "撤销不感兴趣" : "不感兴趣"
        }}</span>
      </button>
      <button
        v-if="!props.assistantOpen"
        class="article-rail__button"
        type="button"
        data-action="open-ai"
        aria-label="AI 阅读助手"
        @click="emit('open-ai')"
      >
        <Sparkles :size="16" aria-hidden="true" />
        <span>AI 阅读助手</span>
      </button>
      <button
        class="article-rail__button"
        type="button"
        data-action="open-note"
        aria-label="我的笔记"
        @click="emit('open-note')"
      >
        <NotebookPen :size="16" aria-hidden="true" />
        <span>我的笔记</span>
      </button>
    </div>

    <AppDialog
      :open="groupDialog"
      title="收藏分组"
      @close="groupDialog = false"
    >
      <fieldset class="favorite-group-options">
        <legend>选择全部适用分组</legend>
        <label v-for="group in groups" :key="group.id">
          <input
            type="checkbox"
            :checked="groupIds.includes(group.id)"
            @change="toggleGroup(group.id)"
          />
          {{ group.name }}
        </label>
        <p v-if="!groupIds.length" class="ui-note">
          不选择任何分组时，收藏保存在“未分组”。
        </p>
      </fieldset>
      <div class="ui-actions">
        <button class="ui-button" type="button" @click="groupDialog = false">
          取消
        </button>
        <button
          class="ui-button ui-button--primary"
          type="button"
          :disabled="busy"
          @click="saveGroups"
        >
          保存分组
        </button>
      </div>
    </AppDialog>
  </div>
</template>

<style scoped>
.article-rail {
  position: fixed;
  z-index: 30;
  right: 24px;
  bottom: 24px;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
}
.article-rail__actions {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 10px;
}
.article-rail__button {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border: 1px solid rgb(255 255 255 / 38%);
  border-radius: 999px;
  background: var(--color-ink);
  box-shadow: 0 12px 34px rgb(7 22 32 / 28%);
  color: var(--color-surface);
  font-size: 0.78rem;
  font-weight: 700;
}
.article-rail__button:hover:not(:disabled) {
  background: var(--color-accent);
}
.article-rail__button:disabled {
  opacity: 0.6;
  cursor: wait;
}
.article-rail__button--quiet {
  min-height: 34px;
  padding: 6px 14px;
  border-color: var(--color-line);
  background: var(--color-surface);
  box-shadow: 0 8px 22px rgb(7 22 32 / 18%);
  color: var(--color-accent);
  font-size: 0.72rem;
}
.article-rail__button--quiet:hover {
  background: var(--color-info);
}
.article-rail__message {
  max-width: 320px;
  margin: 0;
  padding: 10px 14px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  box-shadow: 0 10px 26px rgb(7 22 32 / 18%);
  color: var(--color-muted);
  font-size: 0.78rem;
  line-height: 1.6;
}
.article-rail__message--error {
  color: #8d3030;
}
.favorite-group-options {
  display: grid;
  gap: 10px;
  margin: 0 0 20px;
  padding: 0;
  border: 0;
}
.favorite-group-options legend {
  margin-bottom: 10px;
  font-weight: 700;
}
.favorite-group-options label {
  display: flex;
  align-items: center;
  gap: 8px;
}
.favorite-group-options input {
  accent-color: var(--color-accent);
}
@media (max-width: 640px) {
  .article-rail {
    right: 16px;
    bottom: 16px;
  }
  .article-rail__button {
    width: 46px;
    height: 46px;
    padding: 0;
    justify-content: center;
  }
  .article-rail__button span {
    display: none;
  }
  .article-rail__message {
    max-width: 260px;
  }
}
</style>
