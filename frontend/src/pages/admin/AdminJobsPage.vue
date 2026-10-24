<script setup lang="ts">
import { onMounted, ref } from "vue";
import type {
  AdminJob,
  AuditEvent,
  CleanupPreview,
} from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const jobs = ref<AdminJob[]>([]);
const audit = ref<AuditEvent[]>([]);
const cleanup = ref<CleanupPreview | null>(null);
const scope = ref<CleanupPreview["scope"]>("expired_ai_results");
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
    [jobs.value, audit.value] = await Promise.all([
      services.admin.jobs(),
      services.admin.auditEvents(),
    ]);
  } catch (cause) {
    error.value = messageOf(cause, "任务列表暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function retry(job: AdminJob) {
  error.value = null;
  notice.value = null;
  try {
    const retried = await services.admin.retryJob(job.job_id);
    jobs.value.unshift(retried);
    notice.value = "已建立新的关联任务；未知结果不会自动重发。";
  } catch (cause) {
    error.value = messageOf(cause, "任务重试失败。");
  }
}

async function cancel(job: AdminJob) {
  error.value = null;
  notice.value = null;
  try {
    Object.assign(job, await services.admin.cancelJob(job.job_id));
    notice.value =
      "已提交取消意图。这只表示不再继续等待；已发送的外部请求仍可能完成并产生用量。";
  } catch (cause) {
    error.value = messageOf(cause, "取消任务失败。");
  }
}

async function previewCleanup() {
  error.value = null;
  try {
    cleanup.value = await services.admin.cleanupPreview(scope.value);
    notice.value = "清理预览已生成，没有执行删除。";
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
        <p class="ui-eyebrow">JOBS & CLEANUP · SIMULATED</p>
        <h1>任务与清理</h1>
        <p>
          系统任务进度、失败、重试与清理影响预览。管理端不包含用户私人 AI
          请求、问题或正文。
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取任务…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <div class="ui-table-wrap">
      <table class="ui-table">
        <thead>
          <tr>
            <th>任务</th>
            <th>类型</th>
            <th>状态</th>
            <th>进度</th>
            <th>错误</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="job in jobs" :key="job.job_id">
            <td>
              <small>{{ job.job_id }}</small>
            </td>
            <td>{{ job.kind }}</td>
            <td>
              <span
                class="ui-badge"
                :class="{ 'ui-badge--muted': job.state !== 'succeeded' }"
                >{{ job.state }}</span
              >
            </td>
            <td>{{ job.progress === null ? "未知" : `${job.progress}%` }}</td>
            <td>{{ job.error_code ?? "—" }}</td>
            <td>
              <div class="ui-actions">
                <button
                  v-if="['queued', 'running', 'retry_wait'].includes(job.state)"
                  class="ui-link-button"
                  type="button"
                  @click="cancel(job)"
                >
                  取消
                </button>
                <button
                  v-if="job.retryable"
                  class="ui-link-button"
                  type="button"
                  @click="retry(job)"
                >
                  重试
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="jobs-lower">
      <section class="ui-panel">
        <p class="ui-eyebrow">CLEANUP PREVIEW</p>
        <h2>清理影响预览</h2>
        <div class="cleanup-form">
          <label class="reader-sr-only" for="cleanup-scope">清理范围</label>
          <select id="cleanup-scope" v-model="scope" class="ui-select">
            <option value="expired_ai_results">过期 AI 结果</option>
            <option value="old_snapshots">旧推荐快照</option>
            <option value="stale_temp_files">过期临时文件</option>
            <option value="failed_experiment_artifacts">失败实验产物</option>
          </select>
          <button class="ui-button" type="button" @click="previewCleanup">
            生成预览
          </button>
        </div>
        <template v-if="cleanup">
          <p class="ui-note">
            预览 {{ cleanup.preview_id }} · {{ cleanup.plan_digest }}
          </p>
          <dl class="cleanup-counts">
            <div v-for="(count, key) in cleanup.affected_counts" :key="key">
              <dt>影响 {{ key }}</dt>
              <dd>{{ count }}</dd>
            </div>
            <div
              v-for="(count, key) in cleanup.retained_counts"
              :key="`r-${key}`"
            >
              <dt>保留 {{ key }}</dt>
              <dd>{{ count }}</dd>
            </div>
          </dl>
          <p
            v-for="warning in cleanup.warnings"
            :key="warning"
            class="ui-state"
          >
            {{ warning }}
          </p>
        </template>
      </section>

      <section class="ui-panel">
        <p class="ui-eyebrow">AUDIT</p>
        <h2>脱敏审计事件</h2>
        <ul class="audit-list">
          <li v-for="event in audit" :key="event.id">
            <span class="ui-badge">{{ event.action }}</span>
            <p>{{ event.summary }}</p>
            <small
              >{{ event.actor }} · {{ event.object_type }} ·
              {{ event.created_at }}</small
            >
          </li>
        </ul>
      </section>
    </div>
  </section>
</template>

<style scoped>
small {
  color: var(--color-muted);
  font-size: 0.68rem;
}
.jobs-lower {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-top: 24px;
}
.jobs-lower h2 {
  margin-bottom: 16px;
  font-size: 1.1rem;
}
.cleanup-form {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}
.cleanup-counts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.cleanup-counts div {
  display: flex;
  justify-content: space-between;
  padding: 8px;
  background: var(--color-info);
  font-size: 0.76rem;
}
.cleanup-counts dd {
  margin: 0;
  font-weight: 700;
}
.audit-list {
  display: grid;
  gap: 14px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.audit-list p {
  margin: 7px 0 4px;
  font-size: 0.84rem;
}
.audit-list small {
  color: var(--color-muted);
}
@media (max-width: 800px) {
  .jobs-lower {
    grid-template-columns: 1fr;
  }
}
</style>
