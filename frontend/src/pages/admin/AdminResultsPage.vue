<script setup lang="ts">
import { onMounted, ref } from "vue";
import type {
  ExperimentCase,
  ExperimentComparison,
  ExperimentMetric,
  ExperimentRun,
} from "../../contracts/admin";
import { services } from "../../services";

const runs = ref<ExperimentRun[]>([]);
const selectedIds = ref<string[]>([]);
const metrics = ref<ExperimentMetric[]>([]);
const cases = ref<ExperimentCase[]>([]);
const comparison = ref<ExperimentComparison | null>(null);
const loading = ref(true);
const error = ref(false);

function toggle(runId: string) {
  selectedIds.value = selectedIds.value.includes(runId)
    ? selectedIds.value.filter((item) => item !== runId)
    : [...selectedIds.value, runId];
}

function metricValue(value: number | null): string {
  return value === null ? "不可计算" : value.toFixed(3);
}

async function inspect(runId: string) {
  if (!runId) return;
  error.value = false;
  try {
    [metrics.value, cases.value] = await Promise.all([
      services.admin.metrics(runId),
      services.admin.cases(runId),
    ]);
  } catch {
    error.value = true;
  }
}

async function compare() {
  error.value = false;
  try {
    comparison.value = await services.admin.compare(selectedIds.value);
  } catch {
    error.value = true;
  }
}

async function load() {
  loading.value = true;
  error.value = false;
  try {
    runs.value = await services.admin.experiments();
    if (runs.value[0]) await inspect(runs.value[0].id);
  } catch {
    error.value = true;
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">EXPERIMENT RESULTS · SIMULATED</p>
        <h1>实验结果</h1>
        <p>
          指标、有效/跳过样本、失败案例与同口径比较。数据或协议口径不同时返回不可比较，不混合排名。
        </p>
      </div>
      <RouterLink class="ui-button" to="/admin/experiments"
        >返回实验运行</RouterLink
      >
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取结果…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      实验结果暂时无法读取或比较。
    </p>

    <section class="result-runs" aria-label="选择实验">
      <label v-for="run in runs" :key="run.id">
        <input
          type="checkbox"
          :checked="selectedIds.includes(run.id)"
          @change="toggle(run.id)"
        />
        <span>{{ run.algorithm }} · {{ run.protocol_id }}</span>
        <small>{{ run.id }} · {{ run.state }}</small>
      </label>
    </section>
    <div class="ui-actions">
      <button
        class="ui-button ui-button--primary"
        type="button"
        :disabled="selectedIds.length < 2"
        @click="compare"
      >
        比较所选实验
      </button>
      <span class="ui-note"
        >至少选择两项；不同数据版本或协议不会直接比较。</span
      >
    </div>

    <section v-if="comparison" class="comparison">
      <h2>{{ comparison.comparable ? "同口径比较" : "不可直接比较" }}</h2>
      <p v-if="comparison.reason" class="ui-state ui-state--error">
        {{ comparison.reason }}
      </p>
      <div v-else class="ui-table-wrap">
        <table class="ui-table">
          <thead>
            <tr>
              <th>指标</th>
              <th v-for="(runId, index) in comparison.run_ids" :key="runId">
                运行 {{ index + 1 }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="metric in comparison.metrics" :key="metric.name">
              <td>{{ metric.name }}</td>
              <td v-for="(value, index) in metric.values" :key="index">
                {{ metricValue(value) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <div class="result-detail">
      <section class="ui-panel">
        <p class="ui-eyebrow">RUN METRICS</p>
        <h2>指标明细</h2>
        <div class="ui-table-wrap">
          <table class="ui-table">
            <thead>
              <tr>
                <th>指标</th>
                <th>值</th>
                <th>有效</th>
                <th>跳过</th>
                <th>原因</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="metric in metrics" :key="`${metric.name}-${metric.k}`">
                <td>{{ metric.name }}{{ metric.k ? `@${metric.k}` : "" }}</td>
                <td>{{ metricValue(metric.value) }}</td>
                <td>{{ metric.valid_count }}</td>
                <td>{{ metric.skipped_count }}</td>
                <td>{{ metric.reason ?? "—" }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="ui-panel">
        <p class="ui-eyebrow">CASES</p>
        <h2>失败与边界样例</h2>
        <ul class="case-list">
          <li v-for="item in cases" :key="item.id">
            <span class="ui-badge">{{ item.case_type }}</span>
            {{ item.description }}
          </li>
        </ul>
      </section>
    </div>
    <p class="ui-note result-boundary">
      所有指标均为固定模拟值，不来自 MIND 或真实推荐实验，不能用于报告结论。
    </p>
  </section>
</template>

<style scoped>
.result-runs {
  display: grid;
  gap: 8px;
  margin-bottom: 14px;
}
.result-runs label {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border: 1px solid var(--color-line);
  background: var(--color-surface);
  font-size: 0.82rem;
}
.result-runs input {
  accent-color: var(--color-accent);
}
.result-runs small {
  color: var(--color-muted);
  font-size: 0.68rem;
}
.comparison {
  margin-top: 28px;
}
.comparison h2 {
  margin-bottom: 12px;
  font-size: 1.1rem;
}
.result-detail {
  display: grid;
  grid-template-columns: 1.2fr 0.8fr;
  gap: 18px;
  margin-top: 28px;
}
.result-detail h2 {
  margin-bottom: 16px;
  font-size: 1.1rem;
}
.case-list {
  display: grid;
  gap: 12px;
  padding: 0;
  list-style: none;
  font-size: 0.82rem;
}
.result-boundary {
  margin-top: 24px;
}
@media (max-width: 900px) {
  .result-detail,
  .result-runs label {
    grid-template-columns: 1fr;
  }
}
</style>
