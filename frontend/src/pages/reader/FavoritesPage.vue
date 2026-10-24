<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import AppDialog from "../../components/AppDialog.vue";
import type { Favorite, FavoriteGroup } from "../../contracts/library";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";
import { useReaderStore } from "../../stores/reader";

const route = useRoute();
const router = useRouter();
const reader = useReaderStore();
const groups = ref<FavoriteGroup[]>([]);
const favorites = ref<Favorite[]>([]);
const drafts = ref<Record<string, string[]>>({});
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const newGroupName = ref("");
const activeGroup = computed(() =>
  typeof route.query.group === "string" ? route.query.group : "all",
);
const query = computed(() =>
  typeof route.query.q === "string" ? route.query.q : "",
);
const search = ref(query.value);
const selectedGroup = ref<FavoriteGroup | null>(null);
const groupDialogOpen = ref(false);
const groupName = ref("");
const groupError = ref<string | null>(null);
const removing = ref<Favorite | null>(null);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    const [groupList, page] = await Promise.all([
      services.library.listGroups(),
      services.library.listFavorites({
        ...(activeGroup.value === "ungrouped"
          ? { group_id: "ungrouped" as const }
          : activeGroup.value !== "all"
            ? { group_id: activeGroup.value }
            : {}),
        ...(query.value ? { q: query.value } : {}),
      }),
    ]);
    groups.value = groupList;
    favorites.value = page.items;
    drafts.value = Object.fromEntries(
      page.items.map((item) => [item.article.article_id, [...item.group_ids]]),
    );
  } catch {
    error.value = "收藏暂时无法加载。";
  } finally {
    loading.value = false;
  }
}

function selectGroup(value: string) {
  notice.value = null;
  void router.replace({
    query: { ...route.query, group: value === "all" ? undefined : value },
  });
}

function submitSearch() {
  notice.value = null;
  void router.replace({
    query: {
      ...route.query,
      q: search.value.trim() || undefined,
    },
  });
}

function toggleDraft(favorite: Favorite, groupId: string) {
  const current = drafts.value[favorite.article.article_id] ?? [];
  drafts.value[favorite.article.article_id] = current.includes(groupId)
    ? current.filter((item) => item !== groupId)
    : [...current, groupId];
}

function isDirty(favorite: Favorite): boolean {
  const draft = [...(drafts.value[favorite.article.article_id] ?? [])].sort();
  const existing = [...favorite.group_ids].sort();
  return JSON.stringify(draft) !== JSON.stringify(existing);
}

async function saveGroups(favorite: Favorite) {
  notice.value = null;
  try {
    const updated = await services.library.setFavoriteGroups(
      favorite.article.article_id,
      drafts.value[favorite.article.article_id] ?? [],
      favorite.etag,
    );
    Object.assign(favorite, updated);
    drafts.value[favorite.article.article_id] = [...updated.group_ids];
    groups.value = await services.library.listGroups();
    notice.value = "分组归属已保存。收藏仍只有一条记录。";
  } catch (cause) {
    notice.value = messageOf(cause, "分组保存失败，请重新加载后比较。");
  }
}

async function createGroup() {
  groupError.value = null;
  try {
    await services.library.createGroup(newGroupName.value);
    newGroupName.value = "";
    groups.value = await services.library.listGroups();
    notice.value = "分组已创建。";
  } catch (cause) {
    groupError.value = messageOf(cause, "分组创建失败。");
  }
}

function openGroup(group: FavoriteGroup) {
  selectedGroup.value = group;
  groupName.value = group.name;
  groupError.value = null;
  groupDialogOpen.value = true;
}

async function renameGroup() {
  if (!selectedGroup.value) return;
  groupError.value = null;
  try {
    await services.library.renameGroup(
      selectedGroup.value.id,
      groupName.value,
      selectedGroup.value.etag,
    );
    groupDialogOpen.value = false;
    groups.value = await services.library.listGroups();
    notice.value = "分组已重命名。";
  } catch (cause) {
    groupError.value = messageOf(cause, "重命名失败。");
  }
}

async function deleteGroup() {
  if (!selectedGroup.value) return;
  groupError.value = null;
  try {
    const result = await services.library.deleteGroup(
      selectedGroup.value.id,
      selectedGroup.value.etag,
    );
    groupDialogOpen.value = false;
    notice.value = `分组已删除：移除 ${result.removed_relations} 条组关系，保留 ${result.retained_favorites} 条收藏；笔记不受影响。`;
    if (activeGroup.value === selectedGroup.value.id) selectGroup("all");
    else await load();
  } catch (cause) {
    groupError.value = messageOf(cause, "删除分组失败。");
  }
}

async function removeFavorite() {
  if (!removing.value) return;
  try {
    await services.library.removeFavorite(removing.value.article.article_id);
    notice.value = "收藏已取消；笔记、已读和历史保留。";
    removing.value = null;
    await load();
  } catch (cause) {
    removing.value = null;
    notice.value = messageOf(cause, "取消收藏失败。");
  }
}

function openArticle(articleId: string) {
  const path = route.fullPath;
  reader.rememberLibrarySource(path, window.scrollY);
  reader.openLibraryArticle(articleId, path);
}

watch(
  () => route.fullPath,
  () => {
    if (route.name !== "favorites") return;
    search.value = query.value;
    void load();
  },
);

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">SAVED READING</p>
        <h1>收藏与分组</h1>
        <p>一篇收藏可同时属于多个分组；取消收藏不删除笔记、已读状态和历史。</p>
      </div>
      <form
        class="favorites-search"
        role="search"
        @submit.prevent="submitSearch"
      >
        <label class="reader-sr-only" for="favorite-search">搜索收藏</label>
        <input
          id="favorite-search"
          v-model="search"
          class="ui-input"
          type="search"
          placeholder="搜索标题或摘要"
        />
        <button class="ui-button" type="submit">查找</button>
      </form>
    </header>

    <div class="favorite-groups" aria-label="收藏分组">
      <button
        type="button"
        :aria-pressed="activeGroup === 'all'"
        @click="selectGroup('all')"
      >
        全部收藏
      </button>
      <button
        type="button"
        :aria-pressed="activeGroup === 'ungrouped'"
        @click="selectGroup('ungrouped')"
      >
        未分组
      </button>
      <button
        v-for="group in groups"
        :key="group.id"
        type="button"
        :aria-pressed="activeGroup === group.id"
        @click="selectGroup(group.id)"
      >
        {{ group.name }} <span>{{ group.count }}</span>
      </button>
    </div>

    <section class="group-tools">
      <form class="group-create" @submit.prevent="createGroup">
        <label class="reader-sr-only" for="new-group">新分组名称</label>
        <input
          id="new-group"
          v-model="newGroupName"
          class="ui-input"
          maxlength="40"
          placeholder="新分组名称"
        />
        <button
          class="ui-button"
          type="submit"
          :disabled="!newGroupName.trim()"
        >
          创建分组
        </button>
      </form>
      <div class="group-manage">
        <button
          v-for="group in groups"
          :key="group.id"
          type="button"
          class="ui-link-button"
          @click="openGroup(group)"
        >
          管理「{{ group.name }}」
        </button>
      </div>
      <p v-if="groupError" class="ui-state ui-state--error" role="alert">
        {{ groupError }}
      </p>
    </section>

    <p v-if="loading" class="ui-state" role="status">正在加载收藏…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      <p>{{ error }}</p>
      <button class="ui-button" type="button" @click="load">重试</button>
    </div>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>
    <p v-if="!loading && !error && !favorites.length" class="ui-empty">
      当前视图还没有收藏。可从文章阅读区保存收藏并选择分组。
    </p>

    <div v-if="favorites.length" class="favorite-list">
      <article
        v-for="favorite in favorites"
        :key="favorite.favorite_id"
        class="favorite-item"
      >
        <div class="favorite-item__copy">
          <p class="ui-eyebrow">
            {{ favorite.article.topic?.label ?? "综合" }}
          </p>
          <h2>
            <RouterLink
              :to="{
                name: 'article',
                params: { articleId: favorite.article.article_id },
              }"
              @click="openArticle(favorite.article.article_id)"
            >
              {{ favorite.article.title }}
            </RouterLink>
          </h2>
          <p>{{ favorite.article.summary }}</p>
          <p class="ui-meta">
            <span>{{
              favorite.article.sources.map((source) => source.name).join(" · ")
            }}</span>
            <span v-if="favorite.article.availability === 'withdrawn'"
              >内容已撤回，笔记仍保留</span
            >
          </p>
          <fieldset class="favorite-groups-picker">
            <legend>所属分组</legend>
            <label v-for="group in groups" :key="group.id">
              <input
                type="checkbox"
                :checked="
                  (drafts[favorite.article.article_id] ?? []).includes(group.id)
                "
                @change="toggleDraft(favorite, group.id)"
              />
              {{ group.name }}
            </label>
            <span
              v-if="!(drafts[favorite.article.article_id] ?? []).length"
              class="ui-note"
              >未分组</span
            >
          </fieldset>
        </div>
        <div class="ui-actions favorite-item__actions">
          <button
            class="ui-button"
            type="button"
            :disabled="!isDirty(favorite)"
            @click="saveGroups(favorite)"
          >
            保存分组
          </button>
          <button
            class="ui-link-button"
            type="button"
            @click="removing = favorite"
          >
            取消收藏
          </button>
        </div>
      </article>
    </div>

    <AppDialog
      :open="groupDialogOpen"
      :title="`管理分组：${selectedGroup?.name ?? ''}`"
      @close="groupDialogOpen = false"
    >
      <div class="ui-fields">
        <div class="ui-field">
          <label for="group-rename">分组名称</label>
          <input
            id="group-rename"
            v-model="groupName"
            class="ui-input"
            maxlength="40"
          />
        </div>
        <p class="ui-note">删除分组只移除组关系，不删除收藏与笔记。</p>
        <p v-if="groupError" class="ui-state ui-state--error" role="alert">
          {{ groupError }}
        </p>
        <div class="ui-actions">
          <button
            class="ui-button ui-button--primary"
            type="button"
            @click="renameGroup"
          >
            保存名称
          </button>
          <button
            class="ui-button ui-button--danger"
            type="button"
            @click="deleteGroup"
          >
            删除分组
          </button>
        </div>
      </div>
    </AppDialog>

    <AppDialog
      :open="Boolean(removing)"
      title="取消收藏"
      @close="removing = null"
    >
      <p>取消收藏会移除全部组关系，但保留笔记、已读状态和阅读历史。</p>
      <div class="ui-actions">
        <button class="ui-button" type="button" @click="removing = null">
          保留收藏
        </button>
        <button
          class="ui-button ui-button--danger"
          type="button"
          @click="removeFavorite"
        >
          取消收藏
        </button>
      </div>
    </AppDialog>
  </section>
</template>

<style scoped>
.favorites-search {
  display: flex;
  width: min(100%, 420px);
  gap: 8px;
}
.favorite-groups {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 18px;
}
.favorite-groups button {
  min-height: 40px;
  padding: 7px 13px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-muted);
  font-size: 0.82rem;
  font-weight: 700;
}
.favorite-groups button[aria-pressed="true"] {
  border-color: var(--color-accent);
  background: var(--color-info);
  color: var(--color-accent);
}
.favorite-groups button span {
  margin-left: 4px;
  font-size: 0.7rem;
}
.group-tools {
  display: grid;
  gap: 12px;
  margin-bottom: 26px;
  padding: 18px 20px;
  border: 1px solid var(--color-line);
  background: var(--color-surface);
}
.group-create {
  display: flex;
  max-width: 500px;
  gap: 8px;
}
.group-manage {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
}
.favorite-item {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 22px;
  padding-block: 28px;
  border-top: 1px solid var(--color-line);
}
.favorite-item__copy {
  max-width: 760px;
}
.favorite-item h2 {
  font-size: clamp(1.2rem, 2.4vw, 1.65rem);
}
.favorite-item h2 a {
  color: var(--color-ink);
  text-decoration: none;
}
.favorite-item h2 a:hover {
  color: var(--color-accent);
}
.favorite-item__copy > p {
  color: var(--color-muted);
  font-size: 0.88rem;
}
.favorite-groups-picker {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin: 16px 0 0;
  padding: 0;
  border: 0;
}
.favorite-groups-picker legend {
  margin-bottom: 8px;
  color: var(--color-muted);
  font-size: 0.72rem;
}
.favorite-groups-picker label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.8rem;
}
.favorite-groups-picker input {
  accent-color: var(--color-accent);
}
.favorite-item__actions {
  align-content: start;
}
@media (max-width: 620px) {
  .favorites-search,
  .group-create {
    width: 100%;
    flex-wrap: wrap;
  }
}
</style>
