<script setup lang="ts">
import { onMounted, ref } from "vue";
import AppDialog from "../../components/AppDialog.vue";
import type {
  AdminArticle,
  AdminArticleOrigin,
  CleanupPreview,
} from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const articles = ref<AdminArticle[]>([]);
const query = ref("");
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const selected = ref<AdminArticle | null>(null);
const reason = ref("");
const dialogOpen = ref(false);
const cleanup = ref<CleanupPreview | null>(null);
const cleanupOpen = ref(false);
const origins = ref<AdminArticleOrigin[]>([]);
const originsArticle = ref<AdminArticle | null>(null);
const originsOpen = ref(false);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

function relationshipLabel(value: string): string {
  if (value === "unverified") return "关系未标注";
  return value;
}

function safeExternalUrl(value: string | null): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:"
      ? url.href
      : null;
  } catch {
    return null;
  }
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    articles.value = await services.admin.articles(query.value);
  } catch (cause) {
    error.value = messageOf(cause, "资讯列表暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

function openStateDialog(item: AdminArticle) {
  selected.value = item;
  reason.value = "";
  dialogOpen.value = true;
}

async function saveState() {
  if (!selected.value) return;
  try {
    const next =
      selected.value.display_state === "active" ? "withdrawn" : "active";
    const updated = await services.admin.setDisplayState(
      selected.value.article.article_id,
      next,
      reason.value,
      selected.value.etag,
    );
    const index = articles.value.findIndex(
      (item) => item.article.article_id === updated.article.article_id,
    );
    if (index >= 0) articles.value[index] = updated;
    notice.value =
      next === "withdrawn"
        ? "资讯已撤下；个人笔记、收藏和历史仍保留，需要页面分别提示。"
        : "资讯已恢复展示。";
    dialogOpen.value = false;
  } catch (cause) {
    error.value = messageOf(cause, "展示状态保存失败。");
    dialogOpen.value = false;
  }
}

async function openOrigins(item: AdminArticle) {
  error.value = null;
  try {
    origins.value = await services.admin.articleOrigins(
      item.article.article_id,
    );
    originsArticle.value = item;
    originsOpen.value = true;
  } catch (cause) {
    error.value = messageOf(cause, "资讯出处暂时无法加载。");
  }
}

async function previewCleanup() {
  try {
    cleanup.value = await services.admin.cleanupPreview("expired_ai_results");
    cleanupOpen.value = true;
  } catch (cause) {
    error.value = messageOf(cause, "清理预览失败。");
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">ARTICLE OPERATIONS · SIMULATED</p>
        <h1>资讯管理</h1>
        <p>
          查询文章、出处数量与展示状态。撤下不等于物理删除，也不能隐式删除个人笔记和收藏。
        </p>
      </div>
      <button class="ui-button" type="button" @click="previewCleanup">
        清理影响预览
      </button>
    </header>

    <form class="article-admin-search" role="search" @submit.prevent="load">
      <label class="reader-sr-only" for="admin-article-query"
        >搜索资讯标题</label
      >
      <input
        id="admin-article-query"
        v-model="query"
        class="ui-input"
        type="search"
        placeholder="搜索虚构资讯标题"
      />
      <button class="ui-button" type="submit">查询</button>
    </form>

    <p v-if="loading" class="ui-state" role="status">正在读取资讯…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <div class="ui-table-wrap">
      <table class="ui-table">
        <thead>
          <tr>
            <th>资讯</th>
            <th>主题</th>
            <th>出处</th>
            <th>展示</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in articles" :key="item.article.article_id">
            <td>
              <strong>{{ item.article.title }}</strong
              ><br /><small>{{ item.article.article_id }}</small>
            </td>
            <td>{{ item.article.topic?.label ?? "未分类" }}</td>
            <td>{{ item.origin_count }}</td>
            <td>
              <span
                class="ui-badge"
                :class="{ 'ui-badge--muted': item.display_state !== 'active' }"
                >{{ item.display_state }}</span
              >
            </td>
            <td>
              <div class="ui-actions">
                <button
                  class="ui-link-button"
                  type="button"
                  @click="openOrigins(item)"
                >
                  出处
                </button>
                <button
                  class="ui-link-button"
                  type="button"
                  @click="openStateDialog(item)"
                >
                  {{ item.display_state === "active" ? "撤下" : "恢复" }}
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <AppDialog
      :open="dialogOpen"
      title="变更展示状态"
      @close="dialogOpen = false"
    >
      <p class="ui-note">{{ selected?.article.title }}</p>
      <div class="ui-field">
        <label for="article-state-reason">操作原因</label>
        <textarea
          id="article-state-reason"
          v-model="reason"
          class="ui-textarea"
          rows="4"
          placeholder="说明撤下或恢复原因；个人笔记与收藏保留。"
        />
      </div>
      <div class="ui-actions">
        <button class="ui-button" type="button" @click="dialogOpen = false">
          取消
        </button>
        <button
          class="ui-button ui-button--primary"
          type="button"
          :disabled="!reason.trim()"
          @click="saveState"
        >
          确认保存
        </button>
      </div>
    </AppDialog>

    <AppDialog
      :open="originsOpen"
      :title="`资讯出处：${originsArticle?.article.title ?? ''}`"
      @close="originsOpen = false"
    >
      <ul class="origin-list">
        <li v-for="origin in origins" :key="origin.source_id">
          <strong>{{ origin.source_name }}</strong>
          <span>{{ relationshipLabel(origin.relationship) }}</span>
          <a
            v-if="safeExternalUrl(origin.url)"
            :href="safeExternalUrl(origin.url)!"
            target="_blank"
            rel="noopener noreferrer"
            >{{ origin.url }}</a
          >
          <span v-else>原始链接因安全原因不可打开</span>
        </li>
      </ul>
      <p class="ui-note">
        多个出处不合并为一条资讯以外的统计；相似报道不等于已完成事件聚类或事实核查。
      </p>
    </AppDialog>

    <AppDialog
      :open="cleanupOpen"
      title="清理影响预览"
      @close="cleanupOpen = false"
    >
      <template v-if="cleanup">
        <p><span class="ui-badge">仅预览</span> 范围：{{ cleanup.scope }}</p>
        <p class="ui-note">计划摘要：{{ cleanup.plan_digest }}</p>
        <ul>
          <li v-for="(count, key) in cleanup.affected_counts" :key="key">
            影响 {{ key }}：{{ count }}
          </li>
          <li v-for="(count, key) in cleanup.retained_counts" :key="`r-${key}`">
            保留 {{ key }}：{{ count }}
          </li>
        </ul>
        <p v-for="warning in cleanup.warnings" :key="warning" class="ui-state">
          {{ warning }}
        </p>
      </template>
    </AppDialog>
  </section>
</template>

<style scoped>
.article-admin-search {
  display: flex;
  max-width: 560px;
  gap: 8px;
  margin-bottom: 22px;
}
small {
  color: var(--color-muted);
  font-size: 0.68rem;
}
.origin-list {
  display: grid;
  gap: 0;
  padding: 0;
  list-style: none;
}
.origin-list li {
  display: grid;
  gap: 5px;
  padding-block: 12px;
  border-bottom: 1px solid var(--color-line);
  font-size: 0.8rem;
}
.origin-list span {
  color: var(--color-muted);
  overflow-wrap: anywhere;
}
.origin-list a {
  overflow-wrap: anywhere;
}
</style>
