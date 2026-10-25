<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuPortal,
  DropdownMenuRoot,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "reka-ui";
import {
  FolderPlus,
  MoreHorizontal,
  Pencil,
  Plus,
  Search,
  X,
} from "@lucide/vue";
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
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const newGroupName = ref("");
const showGroupCreate = ref(false);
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
const groupingFavorite = ref<Favorite | null>(null);
const groupingIds = ref<string[]>([]);
const favoriteGroupDialogOpen = ref(false);

const groupById = computed(
  () => new Map(groups.value.map((group) => [group.id, group])),
);
const contextLabel = computed(() => {
  if (activeGroup.value === "all") return "全部收藏";
  if (activeGroup.value === "ungrouped") return "未分组";
  return groupById.value.get(activeGroup.value)?.name ?? "收藏";
});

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

async function createGroup() {
  groupError.value = null;
  try {
    await services.library.createGroup(newGroupName.value);
    newGroupName.value = "";
    showGroupCreate.value = false;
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

function openFavoriteGroups(favorite: Favorite) {
  groupingFavorite.value = favorite;
  groupingIds.value = [...favorite.group_ids];
  favoriteGroupDialogOpen.value = true;
}

function toggleGrouping(groupId: string) {
  groupingIds.value = groupingIds.value.includes(groupId)
    ? groupingIds.value.filter((item) => item !== groupId)
    : [...groupingIds.value, groupId];
}

async function saveFavoriteGroups() {
  if (!groupingFavorite.value) return;
  notice.value = null;
  try {
    const updated = await services.library.setFavoriteGroups(
      groupingFavorite.value.article.article_id,
      groupingIds.value,
      groupingFavorite.value.etag,
    );
    Object.assign(groupingFavorite.value, updated);
    favoriteGroupDialogOpen.value = false;
    groups.value = await services.library.listGroups();
    notice.value = "分组归属已保存。收藏仍只有一条记录。";
  } catch (cause) {
    notice.value = messageOf(cause, "分组保存失败，请重新加载后比较。");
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
  <section class="ui-page library-page">
    <header class="ui-page-header library-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">SAVED READING</p>
        <h1>收藏与分组</h1>
        <p>把稍后再读的报道收进自己的阅读档案；一篇收藏可同时在多个分组。</p>
      </div>
    </header>

    <p v-if="notice" class="ui-state library-notice" role="status">
      {{ notice }}
    </p>

    <div class="library-layout">
      <aside class="library-rail" aria-label="收藏分组侧栏">
        <div class="library-rail__head">
          <span>分组</span>
          <button
            type="button"
            aria-label="新建分组"
            @click="showGroupCreate = !showGroupCreate"
          >
            <Plus :size="16" aria-hidden="true" />
          </button>
        </div>

        <form
          v-if="showGroupCreate"
          class="library-rail__create"
          @submit.prevent="createGroup"
        >
          <label class="reader-sr-only" for="new-group">新分组名称</label>
          <input
            id="new-group"
            v-model="newGroupName"
            maxlength="40"
            placeholder="新分组名称"
            autofocus
          />
          <button type="submit" :disabled="!newGroupName.trim()">创建</button>
        </form>
        <p v-if="groupError" class="library-rail__error" role="alert">
          {{ groupError }}
        </p>

        <nav class="library-groups" aria-label="收藏分组">
          <button
            type="button"
            :aria-current="activeGroup === 'all' ? 'page' : undefined"
            @click="selectGroup('all')"
          >
            <span>全部收藏</span>
          </button>
          <button
            type="button"
            :aria-current="activeGroup === 'ungrouped' ? 'page' : undefined"
            @click="selectGroup('ungrouped')"
          >
            <span>未分组</span>
          </button>
          <div
            v-for="group in groups"
            :key="group.id"
            class="library-group-row"
          >
            <button
              type="button"
              :aria-current="activeGroup === group.id ? 'page' : undefined"
              @click="selectGroup(group.id)"
            >
              <span>{{ group.name }}</span
              ><em>{{ group.count }}</em>
            </button>
            <button
              class="library-group-row__edit"
              type="button"
              :aria-label="`管理分组 ${group.name}`"
              @click="openGroup(group)"
            >
              <Pencil :size="14" aria-hidden="true" />
            </button>
          </div>
        </nav>

        <p class="library-rail__note">
          删除分组只移除组关系，不删除收藏和笔记。
        </p>
      </aside>

      <section class="library-main" aria-labelledby="favorites-list-title">
        <div class="library-toolbar">
          <div>
            <h2 id="favorites-list-title">{{ contextLabel }}</h2>
            <p>{{ favorites.length }} 篇收藏</p>
          </div>
          <form
            class="library-search"
            role="search"
            @submit.prevent="submitSearch"
          >
            <label class="reader-sr-only" for="favorite-search">搜索收藏</label>
            <input
              id="favorite-search"
              v-model="search"
              type="search"
              placeholder="搜索标题或摘要"
            />
            <button type="submit" aria-label="查找收藏">
              <Search :size="16" aria-hidden="true" />
            </button>
          </form>
        </div>

        <p v-if="loading" class="ui-state" role="status">正在加载收藏…</p>
        <div v-if="error" class="ui-state ui-state--error" role="alert">
          <p>{{ error }}</p>
          <button class="ui-button" type="button" @click="load">重试</button>
        </div>
        <div
          v-if="!loading && !error && !favorites.length"
          class="library-empty"
        >
          <span aria-hidden="true">INDEX — 00</span>
          <h2>当前视图还没有收藏</h2>
          <p>
            在文章阅读区点击“收藏”，再回到这里整理分组。笔记、已读和历史与收藏彼此独立。
          </p>
          <RouterLink class="ui-button" to="/discover">去找一篇报道</RouterLink>
        </div>

        <div v-if="favorites.length" class="favorite-list">
          <article
            v-for="favorite in favorites"
            :key="favorite.favorite_id"
            class="favorite-item"
            :class="{
              'favorite-item--with-media':
                favorite.article.cover?.availability === 'available',
            }"
          >
            <div class="favorite-item__copy">
              <p class="favorite-item__eyebrow">
                {{ favorite.article.topic?.label ?? "综合" }}
                <span v-if="favorite.article.viewer_state.is_read">· 已读</span>
                <span v-if="favorite.article.availability === 'withdrawn'"
                  >· 已撤回，笔记保留</span
                >
              </p>
              <h3>
                <RouterLink
                  :to="{
                    name: 'article',
                    params: { articleId: favorite.article.article_id },
                  }"
                  @click="openArticle(favorite.article.article_id)"
                >
                  {{ favorite.article.title }}
                </RouterLink>
              </h3>
              <p v-if="favorite.article.summary" class="favorite-item__summary">
                {{ favorite.article.summary }}
              </p>
              <p class="favorite-item__meta">
                <span>{{
                  favorite.article.sources
                    .map((source) => source.name)
                    .join(" · ")
                }}</span>
                <span>{{
                  favorite.article.published_at ? "已提供日期" : "发布时间缺失"
                }}</span>
              </p>
              <div class="favorite-item__groups" aria-label="所属分组">
                <span class="ui-badge">{{
                  groupById.get(favorite.group_ids[0] ?? "")?.name ?? "未分组"
                }}</span>
                <span
                  v-if="favorite.group_ids.length > 1"
                  class="favorite-item__more"
                  >+{{ favorite.group_ids.length - 1 }}</span
                >
              </div>
            </div>

            <RouterLink
              v-if="favorite.article.cover?.availability === 'available'"
              class="favorite-item__media"
              :to="{
                name: 'article',
                params: { articleId: favorite.article.article_id },
              }"
              tabindex="-1"
              aria-hidden="true"
              @click="openArticle(favorite.article.article_id)"
            >
              <img :src="favorite.article.cover.url" alt="" loading="lazy" />
            </RouterLink>

            <div class="favorite-item__actions">
              <button
                type="button"
                aria-label="整理分组"
                @click="openFavoriteGroups(favorite)"
              >
                <FolderPlus :size="16" aria-hidden="true" />
              </button>
              <DropdownMenuRoot>
                <DropdownMenuTrigger
                  class="favorite-item__more"
                  aria-label="更多收藏操作"
                >
                  <MoreHorizontal :size="18" aria-hidden="true" />
                </DropdownMenuTrigger>
                <DropdownMenuPortal>
                  <DropdownMenuContent
                    class="reka-menu"
                    align="end"
                    :side-offset="6"
                  >
                    <DropdownMenuItem
                      class="reka-menu__item"
                      @select="openFavoriteGroups(favorite)"
                    >
                      <FolderPlus :size="15" aria-hidden="true" /> 整理分组
                    </DropdownMenuItem>
                    <DropdownMenuSeparator class="reka-menu__separator" />
                    <DropdownMenuItem
                      class="reka-menu__item reka-menu__item--danger"
                      @select="removing = favorite"
                    >
                      <X :size="15" aria-hidden="true" /> 取消收藏
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenuPortal>
              </DropdownMenuRoot>
            </div>
          </article>
        </div>
      </section>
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
      :open="favoriteGroupDialogOpen"
      title="整理收藏分组"
      @close="favoriteGroupDialogOpen = false"
    >
      <p class="ui-note">{{ groupingFavorite?.article.title }}</p>
      <fieldset class="favorite-group-options">
        <legend>选择全部适用分组</legend>
        <label v-for="group in groups" :key="group.id">
          <input
            type="checkbox"
            :checked="groupingIds.includes(group.id)"
            @change="toggleGrouping(group.id)"
          />
          <span>{{ group.name }}</span>
        </label>
        <p v-if="!groupingIds.length" class="ui-note">
          不选择任何分组时，收藏保存在“未分组”。
        </p>
      </fieldset>
      <div class="ui-actions">
        <button
          class="ui-button"
          type="button"
          @click="favoriteGroupDialogOpen = false"
        >
          取消
        </button>
        <button
          class="ui-button ui-button--primary"
          type="button"
          @click="saveFavoriteGroups"
        >
          保存分组
        </button>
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
.library-page {
  max-width: var(--reader-frame-max);
  margin-inline: auto;
}
.library-header {
  margin-bottom: 22px;
}
.library-notice {
  margin-bottom: 18px;
}
.library-layout {
  display: grid;
  grid-template-columns: 214px minmax(0, 1fr);
  gap: clamp(24px, 4vw, 48px);
  align-items: start;
}
.library-rail {
  position: sticky;
  top: 22px;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  padding-top: 14px;
  border-top: 1px solid var(--color-line);
}
.library-rail__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  color: var(--color-muted);
  font-size: 0.68rem;
  font-weight: 750;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.library-rail__head button,
.library-group-row__edit,
.favorite-item__actions > button,
.favorite-item__more {
  display: inline-grid;
  width: 30px;
  height: 30px;
  padding: 0;
  place-items: center;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--color-muted);
}
.library-rail__head button:hover,
.library-group-row__edit:hover,
.favorite-item__actions > button:hover,
.favorite-item__more:hover {
  background: var(--color-info);
  color: var(--color-accent);
}
.library-rail__create {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 5px;
  margin-bottom: 12px;
}
.library-rail__create input {
  width: 100%;
  min-width: 0;
  height: 32px;
  padding: 6px 8px;
  border: 1px solid var(--color-line);
  border-radius: 4px;
  font-size: 0.75rem;
}
.library-rail__create button {
  padding: 5px 8px;
  border: 1px solid var(--color-accent);
  border-radius: 4px;
  background: transparent;
  color: var(--color-accent);
  font-size: 0.7rem;
  font-weight: 700;
}
.library-rail__error {
  margin-bottom: 10px;
  color: #8d3030;
  font-size: 0.72rem;
}
.library-groups {
  display: grid;
  min-width: 0;
  max-width: 100%;
  gap: 2px;
}
.library-groups > button,
.library-group-row {
  min-width: 0;
}
.library-groups > button,
.library-group-row > button:first-child {
  display: flex;
  width: 100%;
  min-height: 36px;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 8px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--color-muted);
  font-size: 0.8rem;
  text-align: left;
}
.library-groups > button:hover,
.library-group-row > button:first-child:hover {
  background: var(--color-info);
  color: var(--color-ink);
}
.library-groups > button[aria-current="page"],
.library-group-row > button:first-child[aria-current="page"] {
  background: var(--color-info);
  color: var(--color-accent);
  font-weight: 700;
}
.library-groups em {
  color: var(--color-muted);
  font-size: 0.68rem;
  font-style: normal;
}
.library-group-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 30px;
  align-items: center;
}
.library-rail__note {
  margin-top: 18px;
  color: var(--color-muted);
  font-size: 0.68rem;
  line-height: 1.55;
}
.library-main {
  min-width: 0;
}
.library-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  justify-content: space-between;
  gap: 14px 24px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--color-line);
}
.library-toolbar h2 {
  margin: 0 0 2px;
  font-size: 1rem;
}
.library-toolbar p {
  margin: 0;
  color: var(--color-muted);
  font-size: 0.68rem;
}
.library-search {
  display: flex;
  width: min(100%, 292px);
  align-items: center;
  border-bottom: 1px solid var(--color-ink);
}
.library-search input {
  min-width: 0;
  flex: 1;
  height: 36px;
  padding: 6px 2px;
  border: 0;
  background: transparent;
  font-size: 0.78rem;
}
.library-search button {
  display: inline-grid;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  padding: 0;
  place-items: center;
  border: 0;
  background: transparent;
  color: var(--color-accent);
}
.favorite-list {
  border-top: 1px solid var(--color-line);
}
.favorite-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 36px;
  gap: 18px;
  padding-block: 22px;
  border-bottom: 1px solid var(--color-line);
}
.favorite-item--with-media {
  grid-template-columns: minmax(0, 1fr) 144px 72px;
}
.favorite-item__copy {
  min-width: 0;
}
.favorite-item__eyebrow {
  margin-bottom: 7px;
  color: var(--color-accent);
  font-size: 0.66rem;
  font-weight: 750;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.favorite-item__eyebrow span {
  color: var(--color-muted);
  font-weight: 500;
}
.favorite-item h3 {
  margin-bottom: 7px;
  font-size: clamp(1.05rem, 1.7vw, 1.32rem);
  line-height: 1.28;
  letter-spacing: -0.025em;
}
.favorite-item h3 a {
  color: var(--color-ink);
  text-decoration: none;
}
.favorite-item h3 a:hover {
  color: var(--color-accent);
}
.favorite-item__summary {
  display: -webkit-box;
  margin-bottom: 10px;
  overflow: hidden;
  color: var(--color-muted);
  font-size: 0.8rem;
  line-height: 1.6;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
.favorite-item__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-bottom: 9px;
  color: var(--color-muted);
  font-size: 0.68rem;
}
.favorite-item__groups {
  display: flex;
  align-items: center;
  gap: 6px;
}
.favorite-item__groups .ui-badge {
  font-size: 0.62rem;
}
.favorite-item__more {
  color: var(--color-muted);
  font-size: 0.65rem;
}
.favorite-item__media {
  display: block;
  align-self: start;
  overflow: hidden;
  border-radius: 4px;
  background: var(--color-info);
}
.favorite-item__media img {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
}
.favorite-item__actions {
  display: flex;
  justify-content: flex-end;
  gap: 2px;
}
.favorite-item__actions > button {
  margin-top: 0;
}
.library-empty {
  padding: clamp(46px, 8vw, 84px) 0;
  border-bottom: 1px solid var(--color-line);
}
.library-empty > span {
  color: var(--color-accent);
  font-size: 0.67rem;
  font-weight: 750;
  letter-spacing: 0.14em;
}
.library-empty h2 {
  margin: 14px 0 9px;
  font-size: clamp(1.4rem, 2.4vw, 1.9rem);
  letter-spacing: -0.035em;
}
.library-empty p {
  max-width: 520px;
  margin-bottom: 20px;
  color: var(--color-muted);
  font-size: 0.84rem;
  line-height: 1.65;
}
.favorite-group-options {
  display: grid;
  gap: 10px;
  margin: 0 0 20px;
  padding: 0;
  border: 0;
}
.favorite-group-options legend {
  margin-bottom: 4px;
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
@media (max-width: 900px) {
  .library-layout {
    grid-template-columns: 1fr;
    gap: 20px;
  }
  .library-rail {
    position: static;
    padding-top: 0;
    border-top: 0;
  }
  .library-rail__head,
  .library-rail__note {
    display: none;
  }
  .library-rail {
    overflow: hidden;
  }
  .library-groups {
    display: flex;
    gap: 6px;
    overflow-x: auto;
    padding-bottom: 6px;
    scrollbar-width: thin;
  }
  .library-groups > button,
  .library-group-row {
    flex-shrink: 0;
  }
  .library-group-row {
    display: flex;
  }
  .library-groups > button,
  .library-group-row > button:first-child {
    width: auto;
    min-height: 34px;
    padding-inline: 10px;
    border: 1px solid var(--color-line);
    white-space: nowrap;
  }
  .library-group-row__edit {
    display: none;
  }
  .library-rail__create {
    max-width: 340px;
    margin-bottom: 8px;
  }
}
@media (max-width: 680px) {
  .favorite-item,
  .favorite-item--with-media {
    grid-template-columns: minmax(0, 1fr) 38px;
    gap: 12px;
  }
  .favorite-item__media {
    display: none;
  }
  .favorite-item__actions {
    flex-direction: column;
  }
  .library-toolbar {
    align-items: start;
  }
  .library-search {
    width: 100%;
  }
}
</style>
