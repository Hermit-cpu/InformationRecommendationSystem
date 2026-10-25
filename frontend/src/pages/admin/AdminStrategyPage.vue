<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import type {
  AlgorithmConfig,
  FeatureModel,
  RuntimeConfig,
} from "../../contracts/admin";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const algorithms = ref<AlgorithmConfig[]>([]);
const runtime = ref<RuntimeConfig | null>(null);
const featureModels = ref<FeatureModel[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const form = reactive({
  algorithm: "rule_based" as AlgorithmConfig["algorithm"],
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
    [algorithms.value, runtime.value, featureModels.value] = await Promise.all([
      services.admin.algorithmConfigs(),
      services.admin.runtimeConfig(),
      services.admin.featureModels(),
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
  let parameters: Record<string, unknown>;
  try {
    const parsed: unknown = JSON.parse(form.parameters);
    if (!parsed || Array.isArray(parsed) || typeof parsed !== "object")
      throw new Error();
    parameters = parsed as Record<string, unknown>;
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

const building = ref(false);
const maxFeatures = ref(20000);

async function activateFeatureModel(model: FeatureModel) {
  if (!runtime.value) return;
  error.value = null;
  notice.value = null;
  try {
    runtime.value = await services.admin.updateRuntimeConfig(
      { feature_model_id: model.id },
      runtime.value.etag,
    );
    await load();
    notice.value = "已切换特征模型；已经生成的快照不会重排。";
  } catch (cause) {
    error.value = messageOf(cause, "特征模型切换失败。");
  }
}

async function buildFeatureModel() {
  building.value = true;
  error.value = null;
  notice.value = null;
  try {
    const created = await services.admin.createFeatureModel(
      maxFeatures.value,
      true,
    );
    await load();
    notice.value = `特征模型已构建并启用：${created.document_count} 篇，${created.vocabulary_size} 个词。`;
  } catch (cause) {
    error.value = messageOf(cause, "特征模型构建失败。");
  } finally {
    building.value = false;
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

    <section class="ui-panel feature-panel">
      <div class="feature-panel__head">
        <div>
          <h2>TF-IDF 特征模型</h2>
          <p class="ui-note">
            新文章用当前词表 transform；重建会生成新版本，不原地覆盖旧模型。
          </p>
        </div>
        <div class="feature-panel__actions">
          <label for="feature-max">最大词表</label>
          <input
            id="feature-max"
            v-model.number="maxFeatures"
            class="ui-input"
            type="number"
            min="1000"
            max="50000"
          />
          <button
            class="ui-button ui-button--primary"
            type="button"
            :disabled="building"
            @click="buildFeatureModel"
          >
            {{ building ? "正在构建…" : "构建并启用" }}
          </button>
        </div>
      </div>
      <div class="ui-table-wrap">
        <table class="ui-table">
          <thead>
            <tr>
              <th>版本</th>
              <th>文档数</th>
              <th>词表</th>
              <th>状态</th>
              <th>创建时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="model in featureModels" :key="model.id">
              <td>
                <strong>{{ model.feature_hash.slice(0, 12) }}</strong
                ><br /><small>{{ model.id }}</small>
              </td>
              <td>{{ model.document_count }}</td>
              <td>{{ model.vocabulary_size }}</td>
              <td>
                <span
                  class="ui-badge"
                  :class="{ 'ui-badge--muted': !model.active }"
                  >{{ model.active ? "active" : model.status }}</span
                >
              </td>
              <td>
                {{ model.created_at }}
                <button
                  v-if="!model.active && model.status === 'ready'"
                  class="ui-link-button"
                  type="button"
                  @click="activateFeatureModel(model)"
                >
                  启用
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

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
            <option value="content_based">TF-IDF 内容推荐</option>
            <option value="hybrid">加权混合推荐</option>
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
            >规则/内容/混合参数保存为不可变配置；效果以真实离线实验为准，不显示虚构提升。</small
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
.feature-panel {
  margin-bottom: 24px;
}
.feature-panel__head {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}
.feature-panel__head h2 {
  margin-bottom: 6px;
}
.feature-panel__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.feature-panel__actions .ui-input {
  width: 110px;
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
