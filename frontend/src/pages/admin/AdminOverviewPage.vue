<script setup lang="ts">
import { onMounted, ref } from "vue";
import type { AdminOverview } from "../../contracts/admin";
import { services } from "../../services";
import { isMockData } from "../../services/data-mode";

const overview = ref<AdminOverview | null>(null);
const loading = ref(true);
const error = ref(false);

async function load() {
  loading.value = true;
  error.value = false;
  try {
    overview.value = await services.admin.overview();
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
        <p class="ui-eyebrow">
          {{ isMockData ? "ADMIN OVERVIEW · SIMULATED" : "ADMIN OVERVIEW" }}
        </p>
        <h1>管理总览</h1>
        <p>
          {{
            isMockData
              ? "来源、资讯、近期采集与失败任务摘要。所有数量和状态均为固定模拟值，不是真实采集或实验证据。"
              : "来源、资讯、近期采集与失败任务摘要，数据来自服务端数据库。"
          }}
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取管理摘要…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      <p>管理摘要暂时无法加载。</p>
      <button class="ui-button" type="button" @click="load">重试</button>
    </div>

    <template v-if="overview">
      <div class="overview-stats">
        <article>
          <span>来源</span><strong>{{ overview.source_count }}</strong
          ><small>{{ overview.active_source_count }} 个启用</small>
        </article>
        <article>
          <span>有效资讯</span><strong>{{ overview.article_count }}</strong
          ><small>固定虚构文章</small>
        </article>
        <article>
          <span>近期处理</span
          ><strong>{{ overview.recent_processed_count }}</strong
          ><small>批次条目合计</small>
        </article>
        <article>
          <span>失败 / 未知任务</span><strong>{{ overview.failed_jobs }}</strong
          ><small>未伪装成成功</small>
        </article>
      </div>

      <section class="overview-section">
        <div class="overview-section__head">
          <div>
            <p class="ui-eyebrow">RECENT INGESTION</p>
            <h2>近期采集批次</h2>
          </div>
          <span class="ui-badge ui-badge--muted"
            >{{ isMockData ? "模拟" : "生成于" }} ·
            {{ overview.generated_at }}</span
          >
        </div>
        <div class="ui-table-wrap">
          <table class="ui-table">
            <thead>
              <tr>
                <th>来源</th>
                <th>状态</th>
                <th>处理</th>
                <th>新增</th>
                <th>重复</th>
                <th>拒绝</th>
                <th>错误</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="batch in overview.recent_batches" :key="batch.id">
                <td>{{ batch.source_name }}</td>
                <td>
                  <span
                    class="ui-badge"
                    :class="{
                      'ui-badge--muted':
                        batch.state === 'failed' || batch.state === 'uncertain',
                    }"
                    >{{ batch.state }}</span
                  >
                </td>
                <td>{{ batch.processed_count }}</td>
                <td>{{ batch.inserted_count }}</td>
                <td>{{ batch.duplicate_count }}</td>
                <td>{{ batch.rejected_count }}</td>
                <td>{{ batch.error_code ?? "—" }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div class="overview-links">
        <RouterLink to="/admin/sources"
          >处理来源与采集 <span>→</span></RouterLink
        >
        <RouterLink to="/admin/jobs">查看失败任务 <span>→</span></RouterLink>
        <RouterLink to="/admin/data-quality"
          >核对数据质量 <span>→</span></RouterLink
        >
      </div>
    </template>
  </section>
</template>

<style scoped>
.overview-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-top: 1px solid var(--color-line);
  border-left: 1px solid var(--color-line);
}
.overview-stats article {
  display: grid;
  gap: 8px;
  padding: 22px;
  border-right: 1px solid var(--color-line);
  border-bottom: 1px solid var(--color-line);
}
.overview-stats span,
.overview-stats small {
  color: var(--color-muted);
  font-size: 0.72rem;
}
.overview-stats strong {
  font-size: clamp(1.8rem, 3vw, 2.6rem);
  letter-spacing: -0.04em;
}
.overview-section {
  margin-top: 40px;
}
.overview-section__head {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}
.overview-section h2 {
  margin: 0;
  font-size: 1.3rem;
}
.overview-links {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-top: 26px;
}
.overview-links a {
  display: flex;
  min-height: 98px;
  align-items: end;
  justify-content: space-between;
  padding: 18px;
  border: 1px solid var(--color-line);
  background: var(--color-surface);
  color: var(--color-ink);
  font-weight: 750;
  text-decoration: none;
}
.overview-links a:hover {
  border-color: var(--color-accent);
  color: var(--color-accent);
}
@media (max-width: 800px) {
  .overview-stats,
  .overview-links {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 520px) {
  .overview-stats,
  .overview-links {
    grid-template-columns: 1fr;
  }
}
</style>
