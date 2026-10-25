<script setup lang="ts">
import { onMounted, ref } from "vue";
import type { QualityCount, QualityReport } from "../../contracts/admin";
import { services } from "../../services";

const report = ref<QualityReport | null>(null);
const loading = ref(true);
const error = ref(false);

async function load() {
  loading.value = true;
  error.value = false;
  try {
    report.value = await services.admin.quality();
  } catch {
    error.value = true;
  } finally {
    loading.value = false;
  }
}

function maxCount(counts: QualityCount[]): number {
  return Math.max(1, ...counts.map((item) => item.count));
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">
          {{ report?.simulated ? "DATA QUALITY · SIMULATED" : "DATA QUALITY" }}
        </p>
        <h1>数据质量</h1>
        <p>
          {{
            report?.simulated
              ? "清洗前后计数、重复与缺失、主题和来源分布。统计未知时不能填 0，也不能把模拟样例显示为真实质量结论。"
              : "基于当前服务端文章的清洗、重复、缺失与主题分布统计。"
          }}
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取质量统计…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      <p>质量统计暂时无法加载。</p>
      <button class="ui-button" type="button" @click="load">重试</button>
    </div>

    <template v-if="report">
      <div class="quality-summary">
        <article>
          <span>清洗前</span><strong>{{ report.before_count }}</strong>
        </article>
        <article>
          <span>保留</span><strong>{{ report.after_count }}</strong>
        </article>
        <article>
          <span>重复</span><strong>{{ report.duplicate_count }}</strong>
        </article>
        <article>
          <span>拒绝</span><strong>{{ report.rejected_count }}</strong>
        </article>
        <article>
          <span>缺日期</span><strong>{{ report.missing_dates }}</strong>
        </article>
        <article>
          <span>缺主题</span><strong>{{ report.missing_topics }}</strong>
        </article>
      </div>

      <div class="quality-grid">
        <section class="ui-panel">
          <p class="ui-eyebrow">TOPIC DISTRIBUTION</p>
          <h2>主题分布</h2>
          <div
            v-for="item in report.topic_distribution"
            :key="item.key"
            class="quality-bar"
          >
            <span>{{ item.label }}</span>
            <div>
              <i
                :style="{
                  width: `${(item.count / maxCount(report.topic_distribution)) * 100}%`,
                }"
              />
            </div>
            <strong>{{ item.count }}</strong>
          </div>
        </section>
        <section class="ui-panel">
          <p class="ui-eyebrow">SOURCE DISTRIBUTION</p>
          <h2>来源分布</h2>
          <div
            v-for="item in report.source_distribution"
            :key="item.key"
            class="quality-bar"
          >
            <span>{{ item.label }}</span>
            <div>
              <i
                :style="{
                  width: `${(item.count / maxCount(report.source_distribution)) * 100}%`,
                }"
              />
            </div>
            <strong>{{ item.count }}</strong>
          </div>
        </section>
      </div>

      <p class="quality-note">
        版本 {{ report.quality_version }} · 范围 {{ report.scope }} ·
        {{ report.generated_at }}。{{
          report.simulated
            ? "这是固定模拟统计，不与真实批次、官方 MIND 数据或实验结果对应。"
            : "统计来自当前服务端数据库；不与官方 MIND 数据或实验结果混用。"
        }}
      </p>
    </template>
  </section>
</template>

<style scoped>
.quality-summary {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  border-top: 1px solid var(--color-line);
  border-left: 1px solid var(--color-line);
}
.quality-summary article {
  display: grid;
  gap: 7px;
  padding: 18px;
  border-right: 1px solid var(--color-line);
  border-bottom: 1px solid var(--color-line);
}
.quality-summary span {
  color: var(--color-muted);
  font-size: 0.7rem;
}
.quality-summary strong {
  font-size: 1.65rem;
}
.quality-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-top: 26px;
}
.quality-grid h2 {
  margin-bottom: 18px;
  font-size: 1.1rem;
}
.quality-bar {
  display: grid;
  grid-template-columns: minmax(90px, 0.8fr) minmax(80px, 1.2fr) 30px;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  font-size: 0.78rem;
}
.quality-bar > div {
  height: 7px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--color-line);
}
.quality-bar i {
  display: block;
  height: 100%;
  background: var(--color-accent);
}
.quality-bar strong {
  text-align: right;
}
.quality-note {
  margin-top: 24px;
  color: var(--color-muted);
  font-size: 0.78rem;
}
@media (max-width: 900px) {
  .quality-summary {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 700px) {
  .quality-summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .quality-grid {
    grid-template-columns: 1fr;
  }
}
</style>
