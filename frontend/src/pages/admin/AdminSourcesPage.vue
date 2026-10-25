<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import AppDialog from "../../components/AppDialog.vue";
import type { AdminSource } from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const sources = ref<AdminSource[]>([]);
const loading = ref(true);
const busy = ref(false);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const topics = [
  { code: "world", label: "国际" },
  { code: "politics", label: "政治" },
  { code: "business", label: "财经" },
  { code: "technology", label: "科技" },
  { code: "science", label: "科学" },
  { code: "health", label: "健康" },
  { code: "environment", label: "环境" },
  { code: "culture", label: "文化" },
  { code: "sports", label: "体育" },
  { code: "education", label: "教育" },
];
const form = reactive({
  name: "",
  feed_url: "https://example.invalid/new-feed.xml",
  default_topic: "",
  schedule: "0 */6 * * *",
  rights_policy: "unverified" as AdminSource["rights_policy"],
});
const editing = ref<AdminSource | null>(null);
const editOpen = ref(false);
const editForm = reactive({
  name: "",
  feed_url: "",
  default_topic: "",
  schedule: "",
  rights_policy: "unverified" as AdminSource["rights_policy"],
});

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    sources.value = await services.admin.sources();
  } catch (cause) {
    error.value = messageOf(cause, "来源列表暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function create() {
  busy.value = true;
  error.value = null;
  try {
    const created = await services.admin.createSource({
      ...form,
      default_topic: form.default_topic || null,
    });
    sources.value.push(created);
    form.name = "";
    notice.value = "来源配置已保存，但尚未启用，也不代表网络验证或采集成功。";
  } catch (cause) {
    error.value = messageOf(cause, "来源创建失败。");
  } finally {
    busy.value = false;
  }
}

function openEdit(source: AdminSource) {
  editing.value = source;
  editForm.name = source.name;
  editForm.feed_url = source.feed_url;
  editForm.default_topic = source.default_topic ?? "";
  editForm.schedule = source.schedule;
  editForm.rights_policy = source.rights_policy;
  editOpen.value = true;
}

async function saveEdit() {
  if (!editing.value) return;
  busy.value = true;
  error.value = null;
  try {
    const updated = await services.admin.updateSource(
      editing.value.id,
      { ...editForm, default_topic: editForm.default_topic || null },
      editing.value.etag,
    );
    Object.assign(editing.value, updated);
    editOpen.value = false;
    notice.value = "来源配置已保存；保存不会自动执行网络验证或采集。";
  } catch (cause) {
    error.value = messageOf(cause, "来源配置保存失败。");
  } finally {
    busy.value = false;
  }
}

async function toggle(source: AdminSource) {
  busy.value = true;
  error.value = null;
  try {
    const updated = await services.admin.toggleSource(
      source.id,
      !source.enabled,
      source.etag,
    );
    Object.assign(source, updated);
    notice.value = `${source.name} 已${source.enabled ? "启用" : "停用"}。`;
  } catch (cause) {
    error.value = messageOf(cause, "来源状态保存失败。");
  } finally {
    busy.value = false;
  }
}

async function ingest(source: AdminSource) {
  busy.value = true;
  error.value = null;
  try {
    const job = await services.admin.ingestSource(source.id);
    source.last_job_id = job.job_id;
    source.last_job_state = job.state;
    notice.value = `已提交采集任务 ${job.job_id}；queued 只表示受理，不代表采集成功。`;
  } catch (cause) {
    error.value = messageOf(cause, "采集任务提交失败。");
  } finally {
    busy.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">SOURCES & INGESTION · SIMULATED</p>
        <h1>来源与采集</h1>
        <p>
          保存配置不等于网络可用或获得转载许可。单源失败不阻断其他来源；手动采集会创建真实持久任务。
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取来源…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <form class="ui-panel source-form" @submit.prevent="create">
      <h2>添加来源</h2>
      <div class="ui-fields source-form__fields">
        <div class="ui-field">
          <label for="source-name">名称</label
          ><input
            id="source-name"
            v-model="form.name"
            class="ui-input"
            required
          />
        </div>
        <div class="ui-field">
          <label for="source-url">Feed 地址</label
          ><input
            id="source-url"
            v-model="form.feed_url"
            class="ui-input"
            type="url"
            required
          />
        </div>
        <div class="ui-field">
          <label for="source-topic">默认主题</label>
          <select
            id="source-topic"
            v-model="form.default_topic"
            class="ui-select"
          >
            <option value="">不预设（按来源分类）</option>
            <option
              v-for="topic in topics"
              :key="topic.code"
              :value="topic.code"
            >
              {{ topic.label }}
            </option>
          </select>
          <small>RSS 没有分类时使用；已有分类优先。</small>
        </div>
        <div class="ui-field">
          <label for="source-schedule">采集周期</label
          ><input
            id="source-schedule"
            v-model="form.schedule"
            class="ui-input"
          />
        </div>
        <div class="ui-field">
          <label for="source-rights">许可状态</label>
          <select
            id="source-rights"
            v-model="form.rights_policy"
            class="ui-select"
          >
            <option value="unverified">未核实</option>
            <option value="metadata_only">仅元数据</option>
            <option value="summary_allowed">允许摘要</option>
            <option value="full_text_allowed">允许全文</option>
          </select>
        </div>
      </div>
      <div class="ui-actions">
        <button
          class="ui-button ui-button--primary"
          type="submit"
          :disabled="busy || !form.name.trim()"
        >
          保存配置
        </button>
        <span class="ui-note">保存后默认停用，需显式启用并单独提交采集。</span>
      </div>
    </form>

    <div class="ui-table-wrap source-table">
      <table class="ui-table">
        <thead>
          <tr>
            <th>来源</th>
            <th>状态</th>
            <th>周期</th>
            <th>许可</th>
            <th>最近任务</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="source in sources" :key="source.id">
            <td>
              <strong>{{ source.name }}</strong
              ><br /><small>{{ source.feed_url }}</small>
            </td>
            <td>
              <span
                class="ui-badge"
                :class="{ 'ui-badge--muted': !source.enabled }"
                >{{ source.enabled ? "启用" : "停用" }}</span
              >
            </td>
            <td>{{ source.schedule }}</td>
            <td>{{ source.rights_policy }}</td>
            <td>{{ source.last_job_state ?? "尚无任务" }}</td>
            <td>
              <div class="ui-actions">
                <button
                  class="ui-link-button"
                  type="button"
                  :disabled="busy"
                  @click="openEdit(source)"
                >
                  编辑
                </button>
                <button
                  class="ui-link-button"
                  type="button"
                  :disabled="busy"
                  @click="toggle(source)"
                >
                  {{ source.enabled ? "停用" : "启用" }}
                </button>
                <button
                  class="ui-link-button"
                  type="button"
                  :disabled="busy || !source.enabled"
                  @click="ingest(source)"
                >
                  手动采集
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <AppDialog
      :open="editOpen"
      :title="`编辑来源：${editing?.name ?? ''}`"
      @close="editOpen = false"
    >
      <div class="ui-fields">
        <div class="ui-field">
          <label for="edit-source-name">名称</label>
          <input
            id="edit-source-name"
            v-model="editForm.name"
            class="ui-input"
          />
        </div>
        <div class="ui-field">
          <label for="edit-source-url">Feed 地址</label>
          <input
            id="edit-source-url"
            v-model="editForm.feed_url"
            class="ui-input"
            type="url"
          />
        </div>
        <div class="ui-field">
          <label for="edit-source-topic">默认主题</label>
          <select
            id="edit-source-topic"
            v-model="editForm.default_topic"
            class="ui-select"
          >
            <option value="">不预设（按来源分类）</option>
            <option
              v-for="topic in topics"
              :key="topic.code"
              :value="topic.code"
            >
              {{ topic.label }}
            </option>
          </select>
        </div>
        <div class="ui-field">
          <label for="edit-source-schedule">采集周期</label>
          <input
            id="edit-source-schedule"
            v-model="editForm.schedule"
            class="ui-input"
          />
        </div>
        <div class="ui-field">
          <label for="edit-source-rights">许可状态</label>
          <select
            id="edit-source-rights"
            v-model="editForm.rights_policy"
            class="ui-select"
          >
            <option value="unverified">未核实</option>
            <option value="metadata_only">仅元数据</option>
            <option value="summary_allowed">允许摘要</option>
            <option value="full_text_allowed">允许全文</option>
          </select>
        </div>
        <div class="ui-actions">
          <button class="ui-button" type="button" @click="editOpen = false">
            取消
          </button>
          <button
            class="ui-button ui-button--primary"
            type="button"
            :disabled="busy"
            @click="saveEdit"
          >
            保存配置
          </button>
        </div>
      </div>
    </AppDialog>
  </section>
</template>

<style scoped>
.source-form h2 {
  margin-bottom: 18px;
  font-size: 1.1rem;
}
.source-form__fields {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.source-form .ui-actions {
  margin-top: 18px;
}
.source-table {
  margin-top: 26px;
}
.source-table small {
  color: var(--color-muted);
  font-size: 0.7rem;
  overflow-wrap: anywhere;
}
@media (max-width: 680px) {
  .source-form__fields {
    grid-template-columns: 1fr;
  }
}
</style>
