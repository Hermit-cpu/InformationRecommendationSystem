<script setup lang="ts">
import { onMounted, ref } from "vue";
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

const props = defineProps<{ article: ArticleDetail }>();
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
  <div class="article-personal">
    <div v-if="state" class="ui-actions">
      <button
        class="ui-button"
        type="button"
        :disabled="busy"
        @click="toggleFavorite"
      >
        {{ state.viewer_state.is_favorited ? "已收藏" : "收藏" }}
      </button>
      <button
        v-if="state.viewer_state.is_favorited"
        class="ui-link-button"
        type="button"
        @click="openGroups"
      >
        管理分组
      </button>
      <button
        class="ui-link-button"
        type="button"
        :disabled="busy"
        @click="toggleFeedback"
      >
        {{ state.viewer_state.is_disliked ? "撤销不感兴趣" : "不感兴趣" }}
      </button>
      <span v-if="state.note_status === 'active'" class="ui-badge"
        >已有笔记</span
      >
      <span v-if="state.viewer_state.is_read" class="ui-badge ui-badge--muted"
        >已读</span
      >
    </div>
    <p v-if="notice" class="article-personal__message" role="status">
      {{ notice }}
    </p>
    <p
      v-if="error"
      class="article-personal__message article-personal__message--error"
      role="alert"
    >
      {{ error }}
    </p>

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
.article-personal {
  margin: 4px 0 28px;
}
.article-personal__message {
  margin: 12px 0 0;
  color: var(--color-muted);
  font-size: 0.8rem;
}
.article-personal__message--error {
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
</style>
