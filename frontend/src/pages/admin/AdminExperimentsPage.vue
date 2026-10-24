<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import type { DatasetVersion, ExperimentRun } from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const runs = ref<ExperimentRun[]>([]);
const datasets = ref<DatasetVersion[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const form = reactive({
  dataset_version_id: "",
  protocol_id: "click-ranking-v1",
  algorithm: "hybrid" as ExperimentRun["algorithm"],
  parameters: '{\n  "rule_weight": 0.45,\n  "content_weight": 0.45\n}',
});
const readyDatasets = computed(() =>
  datasets.value.filter((item) => item.status === "ready"),
);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    [runs.value, datasets.value] = await Promise.all([
      services.admin.experiments(),
      services.admin.datasets(),
    ]);
    if (!form.dataset_version_id) {
      form.dataset_version_id = readyDatasets.value[0]?.id ?? "";
    }
  } catch (cause) {
    error.value = messageOf(cause, "实验列表暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function create() {
  error.value = null;
  notice.value = null;
  let parameters: Record<string, number | string | boolean>;
  try {
    const parsed: unknown = JSON.parse(form.parameters);
    if (!parsed || Array.isArray(parsed) || typeof parsed !== "object")
      throw new Error();
    parameters = parsed as Record<string, number | string | boolean>;
  } catch {
    error.value = "参数必须是有效 JSON 对象。";
    return;
  }
  try {
    const created = await services.admin.createExperiment({
      dataset_version_id: form.dataset_version_id,
      protocol_id: form.protocol_id,
      algorithm: form.algorithm,
      parameters,
    });
    runs.value.push(created);
    notice.value = "实验已受理为模拟任务；只有实际结果完成后才能比较指标。";
  } catch (cause) {
    error.value = messageOf(cause, "实验创建失败。");
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">EXPERIMENT RUNS · SIMULATED</p>
        <h1>实验运行</h1>
        <p>
          选择已准备数据、固定协议和算法参数。失败不是 0
          分成功，未知结果也不能被当成完成。
        </p>
      </div>
      <RouterLink class="ui-button" to="/admin/experiment-results"
        >查看结果比较</RouterLink
      >
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取实验…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <div class="experiment-layout">
      <div class="ui-table-wrap">
        <table class="ui-table">
          <thead>
            <tr>
              <th>实验</th>
              <th>算法</th>
              <th>数据版本</th>
              <th>协议</th>
              <th>状态</th>
              <th>创建时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="run in runs" :key="run.id">
              <td>
                <small>{{ run.id }}</small>
              </td>
              <td>{{ run.algorithm }}</td>
              <td>
                <small>{{ run.dataset_version_id }}</small>
              </td>
              <td>
                {{ run.protocol_id }}<br /><small>{{
                  run.protocol_hash
                }}</small>
              </td>
              <td>
                <span
                  class="ui-badge"
                  :class="{ 'ui-badge--muted': run.state !== 'succeeded' }"
                  >{{ run.state }}</span
                >
              </td>
              <td>{{ run.created_at }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <form class="ui-panel ui-fields" @submit.prevent="create">
        <h2>创建模拟实验</h2>
        <div class="ui-field">
          <label for="experiment-dataset">数据版本</label>
          <select
            id="experiment-dataset"
            v-model="form.dataset_version_id"
            class="ui-select"
          >
            <option
              v-for="dataset in readyDatasets"
              :key="dataset.id"
              :value="dataset.id"
            >
              {{ dataset.dataset_name }}
            </option>
          </select>
          <small v-if="!readyDatasets.length">没有已准备的数据集。</small>
        </div>
        <div class="ui-field">
          <label for="experiment-protocol">协议</label>
          <select
            id="experiment-protocol"
            v-model="form.protocol_id"
            class="ui-select"
          >
            <option value="click-ranking-v1">click-ranking-v1</option>
            <option value="click-ranking-v2">click-ranking-v2</option>
          </select>
        </div>
        <div class="ui-field">
          <label for="experiment-algorithm">算法</label>
          <select
            id="experiment-algorithm"
            v-model="form.algorithm"
            class="ui-select"
          >
            <option value="rule_based">规则基线</option>
            <option value="content_based">内容推荐</option>
            <option value="hybrid">混合推荐</option>
          </select>
        </div>
        <div class="ui-field">
          <label for="experiment-params">参数 JSON</label>
          <textarea
            id="experiment-params"
            v-model="form.parameters"
            class="ui-textarea"
            rows="7"
          />
        </div>
        <button
          class="ui-button ui-button--primary"
          type="submit"
          :disabled="!form.dataset_version_id"
        >
          提交模拟实验
        </button>
      </form>
    </div>
  </section>
</template>

<style scoped>
.experiment-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(300px, 0.6fr);
  gap: 20px;
  align-items: start;
}
.experiment-layout h2 {
  margin-bottom: 16px;
  font-size: 1.1rem;
}
small {
  color: var(--color-muted);
  font-size: 0.66rem;
  overflow-wrap: anywhere;
}
@media (max-width: 940px) {
  .experiment-layout {
    grid-template-columns: 1fr;
  }
}
</style>
