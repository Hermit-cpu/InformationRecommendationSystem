<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import type { AlgorithmConfig, RuntimeConfig } from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const algorithms = ref<AlgorithmConfig[]>([]);
const runtime = ref<RuntimeConfig | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const form = reactive({
  algorithm: "hybrid" as AlgorithmConfig["algorithm"],
  parameters:
    '{\n  "rule_weight": 0.45,\n  "content_weight": 0.45,\n  "exploration_ratio": 0.1\n}',
});

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    [algorithms.value, runtime.value] = await Promise.all([
      services.admin.algorithmConfigs(),
      services.admin.runtimeConfig(),
    ]);
  } catch (cause) {
    error.value = messageOf(cause, "策略配置暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function activate(item: AlgorithmConfig) {
  if (!runtime.value) return;
  error.value = null;
  notice.value = null;
  try {
    runtime.value = await services.admin.updateRuntimeConfig(
      { recommendations_algorithm_id: item.id },
      runtime.value.etag,
    );
    await load();
    notice.value = "个人推荐已切换到新版本。已经生成的快照顺序保持不变。";
  } catch (cause) {
    error.value = messageOf(cause, "算法版本切换失败。");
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
    error.value = "参数必须是有效的 JSON 对象。";
    return;
  }
  try {
    const created = await services.admin.createAlgorithm(
      form.algorithm,
      parameters,
    );
    algorithms.value.push(created);
    notice.value = "已创建新的草稿配置版本；旧版本未被覆盖，当前快照不会重排。";
  } catch (cause) {
    error.value = messageOf(cause, "算法配置创建失败。");
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">RECOMMENDATION STRATEGY · SIMULATED</p>
        <h1>推荐策略</h1>
        <p>
          规则、内容与混合算法配置。新参数保存为不可变草稿，不覆盖旧版本，也不重排已经生成的名单。
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取策略配置…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <div v-if="runtime" class="runtime-panel">
      <div>
        <span>个人推荐</span
        ><strong>{{
          algorithms.find(
            (item) => item.id === runtime?.recommendations_algorithm_id,
          )?.algorithm ?? "未找到"
        }}</strong>
      </div>
      <div>
        <span>全球要闻</span
        ><strong>{{
          algorithms.find((item) => item.id === runtime?.world_algorithm_id)
            ?.algorithm ?? "未找到"
        }}</strong>
      </div>
      <div>
        <span>特征版本</span
        ><strong>{{ runtime.feature_model_version }}</strong>
      </div>
      <div>
        <span>运行时 revision</span><strong>{{ runtime.revision }}</strong>
      </div>
    </div>

    <div class="strategy-grid">
      <div class="ui-table-wrap">
        <table class="ui-table">
          <thead>
            <tr>
              <th>算法</th>
              <th>状态</th>
              <th>Schema</th>
              <th>Config hash</th>
              <th>参数</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in algorithms" :key="item.id">
              <td>
                <strong>{{ item.algorithm }}</strong
                ><br /><small>{{ item.id }}</small>
              </td>
              <td>
                <span
                  class="ui-badge"
                  :class="{ 'ui-badge--muted': item.status !== 'active' }"
                  >{{ item.status }}</span
                >
              </td>
              <td>{{ item.schema_version }}</td>
              <td>
                <small>{{ item.config_hash }}</small>
              </td>
              <td>
                <code>{{ JSON.stringify(item.parameters) }}</code>
              </td>
              <td>
                <button
                  v-if="
                    runtime &&
                    runtime.recommendations_algorithm_id !== item.id &&
                    item.status !== 'draft'
                  "
                  class="ui-link-button"
                  type="button"
                  @click="activate(item)"
                >
                  设为推荐版本
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <form class="ui-panel ui-fields" @submit.prevent="create">
        <h2>创建参数草稿</h2>
        <div class="ui-field">
          <label for="algorithm-type">算法</label>
          <select
            id="algorithm-type"
            v-model="form.algorithm"
            class="ui-select"
          >
            <option value="rule_based">规则基线</option>
            <option value="content_based">内容推荐</option>
            <option value="hybrid">混合推荐</option>
          </select>
        </div>
        <div class="ui-field">
          <label for="algorithm-params">参数 JSON</label>
          <textarea
            id="algorithm-params"
            v-model="form.parameters"
            class="ui-textarea"
            rows="8"
          />
          <small
            >只接受白名单参数；模拟端不执行推荐计算，不显示虚构效果提升。</small
          >
        </div>
        <button class="ui-button ui-button--primary" type="submit">
          保存为新版本
        </button>
      </form>
    </div>
  </section>
</template>

<style scoped>
.runtime-panel {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin-bottom: 24px;
  border-top: 1px solid var(--color-line);
  border-left: 1px solid var(--color-line);
}
.runtime-panel div {
  display: grid;
  gap: 6px;
  padding: 16px;
  border-right: 1px solid var(--color-line);
  border-bottom: 1px solid var(--color-line);
}
.runtime-panel span {
  color: var(--color-muted);
  font-size: 0.7rem;
}
.runtime-panel strong {
  font-size: 0.9rem;
}
.strategy-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(280px, 0.6fr);
  gap: 20px;
  align-items: start;
}
.strategy-grid h2 {
  margin-bottom: 16px;
  font-size: 1.1rem;
}
code,
small {
  color: var(--color-muted);
  font-size: 0.68rem;
  overflow-wrap: anywhere;
}
@media (max-width: 920px) {
  .runtime-panel {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .strategy-grid {
    grid-template-columns: 1fr;
  }
}
</style>
