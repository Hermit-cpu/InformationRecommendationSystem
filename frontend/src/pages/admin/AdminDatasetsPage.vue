<script setup lang="ts">
import { onMounted, ref } from "vue";
import type { DatasetVersion } from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const datasets = ref<DatasetVersion[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    datasets.value = await services.admin.datasets();
  } catch (cause) {
    error.value = messageOf(cause, "数据集列表暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function importDataset(dataset: DatasetVersion) {
  error.value = null;
  notice.value = null;
  try {
    const job = await services.admin.importDataset(dataset.id);
    dataset.status = "preparing";
    notice.value = `已受理模拟导入任务 ${job.job_id}；完成前不能创建实验。`;
  } catch (cause) {
    error.value = messageOf(cause, "导入任务提交失败。");
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">EXPERIMENT DATA · SIMULATED</p>
        <h1>实验数据集</h1>
        <p>
          数据版本、划分说明、质量摘要与准备状态。MIND
          与真实账号、新闻库保持隔离；未准备不能显示为成功。
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取数据集…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <div class="dataset-list">
      <article
        v-for="dataset in datasets"
        :key="dataset.id"
        class="dataset-item"
      >
        <div>
          <p class="ui-eyebrow">{{ dataset.status }}</p>
          <h2>{{ dataset.dataset_name }}</h2>
          <p>{{ dataset.split_description }}</p>
          <p class="ui-meta">
            <span>{{ dataset.sample_count }} 样本</span
            ><span>{{ dataset.manifest_hash }}</span>
          </p>
          <p class="ui-note">{{ dataset.quality_summary }}</p>
        </div>
        <button
          v-if="dataset.status === 'not_ready' || dataset.status === 'failed'"
          class="ui-button"
          type="button"
          @click="importDataset(dataset)"
        >
          提交模拟导入
        </button>
        <span
          v-else
          class="ui-badge"
          :class="{ 'ui-badge--muted': dataset.status !== 'ready' }"
          >{{ dataset.status }}</span
        >
      </article>
    </div>

    <p class="ui-note dataset-boundary">
      本页没有下载或核验
      MIND，也没有创建真实阅读账号。实验数据版本只用于检查前端状态。
    </p>
  </section>
</template>

<style scoped>
.dataset-list {
  border-top: 1px solid var(--color-line);
}
.dataset-item {
  display: flex;
  flex-wrap: wrap;
  align-items: start;
  justify-content: space-between;
  gap: 24px;
  padding-block: 26px;
  border-bottom: 1px solid var(--color-line);
}
.dataset-item > div {
  max-width: 800px;
}
.dataset-item h2 {
  margin-bottom: 10px;
  font-size: 1.25rem;
}
.dataset-item p {
  color: var(--color-muted);
  font-size: 0.84rem;
}
.dataset-boundary {
  margin-top: 22px;
}
</style>
