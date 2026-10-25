<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import type { AdminArticle, Curation } from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const curations = ref<Curation[]>([]);
const articles = ref<AdminArticle[]>([]);
const articleId = ref("");
const position = ref(1);
const validUntil = ref("");
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const activeArticles = computed(() =>
  articles.value.filter((item) => item.display_state === "active"),
);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    [curations.value, articles.value] = await Promise.all([
      services.admin.curations(),
      services.admin.articles(),
    ]);
    articleId.value = activeArticles.value[0]?.article.article_id ?? "";
  } catch (cause) {
    error.value = messageOf(cause, "要闻编排暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function create() {
  if (!articleId.value) return;
  error.value = null;
  try {
    const created = await services.admin.createCuration(
      articleId.value,
      position.value,
      validUntil.value ? new Date(validUntil.value).toISOString() : null,
    );
    curations.value.push(created);
    notice.value = "精选已创建。精选变化不会改写旧快照中的顺序。";
  } catch (cause) {
    error.value = messageOf(cause, "精选创建失败。");
  }
}

async function withdraw(curation: Curation) {
  error.value = null;
  try {
    Object.assign(
      curation,
      await services.admin.withdrawCuration(curation.id, curation.etag),
    );
    notice.value = "精选已撤下；旧快照顺序保持不变，失效标识不再显示。";
  } catch (cause) {
    error.value = messageOf(cause, "撤下精选失败。");
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">WORLD BRIEFING · SIMULATED</p>
        <h1>要闻编排</h1>
        <p>
          自动名单与管理精选分开处理。创建、撤回和有效期变化不修改已生成的列表，只影响后续要闻更新。
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取要闻编排…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <form class="ui-panel curation-form" @submit.prevent="create">
      <div class="ui-fields curation-form__fields">
        <div class="ui-field">
          <label for="curation-article">资讯</label>
          <select id="curation-article" v-model="articleId" class="ui-select">
            <option
              v-for="item in activeArticles"
              :key="item.article.article_id"
              :value="item.article.article_id"
            >
              {{ item.article.title }}
            </option>
          </select>
        </div>
        <div class="ui-field">
          <label for="curation-position">位置</label
          ><input
            id="curation-position"
            v-model.number="position"
            class="ui-input"
            type="number"
            min="1"
            max="20"
          />
        </div>
        <div class="ui-field">
          <label for="curation-until">展示期限</label
          ><input
            id="curation-until"
            v-model="validUntil"
            class="ui-input"
            type="datetime-local"
          /><small>留空表示不预设截止时间；精选变化会在后续快照中生效。</small>
        </div>
      </div>
      <button class="ui-button ui-button--primary" type="submit">
        创建精选
      </button>
    </form>

    <div class="ui-table-wrap curation-table">
      <table class="ui-table">
        <thead>
          <tr>
            <th>位置</th>
            <th>资讯</th>
            <th>状态</th>
            <th>有效期</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in curations" :key="item.id">
            <td>{{ item.position }}</td>
            <td>{{ item.article.title }}</td>
            <td>
              <span
                class="ui-badge"
                :class="{ 'ui-badge--muted': item.state !== 'active' }"
                >{{ item.state }}</span
              >
            </td>
            <td>{{ item.valid_until ?? "未设截止" }}</td>
            <td>
              <button
                v-if="item.state === 'active'"
                class="ui-link-button"
                type="button"
                @click="withdraw(item)"
              >
                撤下
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.curation-form {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 18px;
  margin-bottom: 24px;
}
.curation-form__fields {
  flex: 1 1 720px;
  grid-template-columns: 2fr 0.5fr 1fr;
}
.curation-table {
  margin-top: 0;
}
@media (max-width: 760px) {
  .curation-form__fields {
    grid-template-columns: 1fr;
  }
}
</style>
