<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import AppDialog from "../../components/AppDialog.vue";
import type { ModelConfig, ModelProtocol } from "../../contracts/ai";
import { useUnsavedGuard } from "../../features/common/use-unsaved-guard";
import { services } from "../../services";
import { isMockData } from "../../services/data-mode";
import { ReaderServiceError } from "../../services/types";

const protocols = ref<ModelProtocol[]>([]);
const config = ref<ModelConfig | null>(null);
const etag = ref("");
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const saving = ref(false);
const validating = ref(false);
const deleteDialogOpen = ref(false);
const form = ref({
  protocol: "openai_chat_completions",
  base_url: "https://example.invalid/v1",
  model_name: "fictional-demo-model",
  api_key: "",
});
const savedForm = ref(JSON.stringify(form.value));
const formDirty = computed(
  () => JSON.stringify(form.value) !== savedForm.value,
);
const {
  dialogOpen: leaveDialogOpen,
  confirmLeave,
  cancelLeave,
} = useUnsavedGuard(() => formDirty.value);

function rememberSavedForm() {
  savedForm.value = JSON.stringify(form.value);
}

function detailOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    const [available, current] = await Promise.all([
      services.ai.protocols(),
      services.ai.getModelConfig(),
    ]);
    protocols.value = available;
    config.value = current?.data ?? null;
    etag.value = current?.etag ?? "";
    if (current) {
      form.value = {
        protocol: current.data.protocol,
        base_url: current.data.base_url,
        model_name: current.data.model_name,
        api_key: "",
      };
    }
    rememberSavedForm();
  } catch {
    error.value = "模型配置暂时无法加载。基础阅读不受影响。";
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  error.value = null;
  notice.value = null;
  try {
    const saved = await services.ai.saveModelConfig(
      {
        ...form.value,
        ...(form.value.api_key ? { api_key: form.value.api_key } : {}),
        acknowledge_possible_usage: false,
      },
      etag.value || null,
    );
    config.value = saved.data;
    etag.value = saved.etag;
    form.value.api_key = "";
    rememberSavedForm();
    notice.value = "配置已保存，但尚未校验。保存本身不会发起收费请求。";
  } catch (cause) {
    error.value = detailOf(cause, "配置保存失败。请检查地址和密钥。");
  } finally {
    saving.value = false;
  }
}

async function validate() {
  if (!config.value || formDirty.value) {
    await save();
    if (!config.value || formDirty.value) return;
  }
  validating.value = true;
  error.value = null;
  notice.value = null;
  try {
    const result = await services.ai.validateModelConfig(config.value.revision);
    config.value = result.data;
    etag.value = result.etag;
    const label = isMockData ? "模拟校验" : "校验";
    if (result.data.validation_status === "failed") {
      error.value = isMockData
        ? "模拟校验失败。真实接入时应检查协议、地址、密钥与模型名称。"
        : `校验失败（${result.data.validation_error ?? "provider_error"}）。请检查协议、地址、密钥与模型名称。`;
    } else if (result.data.validation_status === "unknown") {
      error.value = `${label}结果未知：请求可能已发出，不自动重试，也不假设成功。`;
    } else {
      notice.value = isMockData
        ? "模拟校验已完成。真实接入时这一步可能产生模型用量。"
        : "校验已完成；本次小调用可能产生模型用量。";
    }
  } catch (cause) {
    error.value = detailOf(cause, isMockData ? "模拟校验失败。" : "校验失败。");
  } finally {
    validating.value = false;
  }
}

async function remove() {
  if (!config.value) return;
  try {
    await services.ai.deleteModelConfig(etag.value);
    config.value = null;
    etag.value = "";
    rememberSavedForm();
    deleteDialogOpen.value = false;
    notice.value = "配置已删除。已发送的真实请求仍可能完成并产生用量。";
  } catch (cause) {
    deleteDialogOpen.value = false;
    error.value = detailOf(cause, "删除失败，请重新加载配置。");
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page model-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">PERSONAL MODEL SERVICE</p>
        <h1>个人模型服务</h1>
        <p>
          每位用户只使用自己的配置。未配置或配置失败不会阻断资讯阅读、推荐、收藏和笔记。
        </p>
      </div>
      <RouterLink class="ui-button" to="/me">返回我的</RouterLink>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在加载模型配置…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <div class="model-layout">
      <form class="ui-panel ui-fields" @submit.prevent="save">
        <div class="model-status">
          <span class="ui-badge">{{
            formDirty ? "有未保存修改" : config ? "已保存" : "未配置"
          }}</span>
          <span v-if="config" class="ui-badge ui-badge--muted">{{
            config.validation_status
          }}</span>
          <span v-if="config" class="ui-badge ui-badge--muted"
            >revision {{ config.revision }}</span
          >
        </div>
        <div class="ui-field">
          <label for="model-protocol">协议</label>
          <select id="model-protocol" v-model="form.protocol" class="ui-select">
            <option
              v-for="protocol in protocols"
              :key="protocol.id"
              :value="protocol.id"
            >
              {{ protocol.name }}
            </option>
          </select>
          <small>{{
            protocols.find((item) => item.id === form.protocol)?.description
          }}</small>
        </div>
        <div class="ui-field">
          <label for="model-url">服务基础地址</label>
          <input
            id="model-url"
            v-model="form.base_url"
            class="ui-input"
            type="url"
            autocomplete="off"
          />
          <small
            >只接受
            HTTPS。协议或地址变化时必须重新输入密钥，旧密钥不会自动发往新地址。</small
          >
        </div>
        <div class="ui-field">
          <label for="model-name">模型名称</label>
          <input
            id="model-name"
            v-model="form.model_name"
            class="ui-input"
            autocomplete="off"
          />
        </div>
        <div class="ui-field">
          <label for="model-key">{{
            config?.has_secret
              ? isMockData
                ? "更新演示密钥（留空保留）"
                : "更新 API Key（留空保留）"
              : isMockData
                ? "演示密钥"
                : "API Key"
          }}</label>
          <input
            id="model-key"
            v-model="form.api_key"
            class="ui-input"
            type="password"
            autocomplete="off"
            :placeholder="isMockData ? 'demo-…' : '输入 API Key'"
          />
          <small>
            {{
              isMockData
                ? "模拟模式只接受以 demo- 开头的虚构密钥；配置只保存在当前内存。"
                : "密钥由服务端加密保存、只写不读；留空表示保留现有密钥。"
            }}
            <template v-if="config?.has_secret"
              >当前密钥：{{ config.secret_hint }}</template
            >
          </small>
        </div>
        <div class="ui-actions">
          <button
            class="ui-button ui-button--primary"
            type="submit"
            :disabled="saving"
          >
            {{ saving ? "正在保存…" : "保存配置" }}
          </button>
          <button
            class="ui-button"
            type="button"
            :disabled="!config || validating"
            @click="validate"
          >
            {{
              validating ? "正在校验…" : isMockData ? "模拟校验" : "校验配置"
            }}
          </button>
          <button
            v-if="config"
            class="ui-button ui-button--danger"
            type="button"
            @click="deleteDialogOpen = true"
          >
            删除配置
          </button>
        </div>
      </form>

      <aside class="model-note">
        <p class="ui-eyebrow">BOUNDARIES</p>
        <h2>模型边界</h2>
        <ul>
          <li>保存只记录配置，不发起收费测试。</li>
          <li>校验按钮是单独的显式小调用，可能产生用量。</li>
          <li>完整密钥永不回显；服务端加密保存。</li>
          <li>切换账号后不能读取其他用户的配置。</li>
          <li>解读和追问只使用获准的文章材料，不自动联网。</li>
        </ul>
      </aside>
    </div>

    <AppDialog
      :open="deleteDialogOpen"
      title="删除模型配置"
      @close="deleteDialogOpen = false"
    >
      <p>
        删除后，新生成和追问将要求重新配置。已发出的真实请求仍可能完成并产生用量。
      </p>
      <div class="ui-actions">
        <button
          class="ui-button"
          type="button"
          @click="deleteDialogOpen = false"
        >
          取消
        </button>
        <button
          class="ui-button ui-button--danger"
          type="button"
          @click="remove"
        >
          确认删除
        </button>
      </div>
    </AppDialog>

    <AppDialog
      :open="leaveDialogOpen"
      title="模型配置尚未保存"
      @close="cancelLeave"
    >
      <p>当前配置有未保存修改。离开后输入会丢弃；密钥不会写入浏览器存储。</p>
      <div class="ui-actions">
        <button class="ui-button" type="button" @click="cancelLeave">
          继续编辑
        </button>
        <button
          class="ui-button ui-button--danger"
          type="button"
          @click="confirmLeave"
        >
          放弃修改并离开
        </button>
      </div>
    </AppDialog>
  </section>
</template>

<style scoped>
.model-page {
  max-width: var(--reader-frame-max);
  margin-inline: auto;
}
.model-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(250px, 0.55fr);
  gap: 22px;
  align-items: start;
}
.model-status {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.model-note {
  padding: 24px;
  border-top: 2px solid var(--color-accent);
  background: var(--color-info);
}
.model-note h2 {
  margin-bottom: 16px;
  font-size: 1.1rem;
}
.model-note ul {
  display: grid;
  gap: 10px;
  margin: 0;
  padding-left: 18px;
  color: var(--color-muted);
  font-size: 0.82rem;
  line-height: 1.65;
}
@media (max-width: 800px) {
  .model-layout {
    grid-template-columns: 1fr;
  }
}
</style>
