<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import type { TranslationConfig } from "../../contracts/admin";
import { services } from "../../services";
import { isMockData } from "../../services/data-mode";
import { ReaderServiceError } from "../../services/types";

const config = ref<TranslationConfig | null>(null);
const loading = ref(true);
const saving = ref(false);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const form = reactive({
  enabled: false,
  base_url: "",
  model: "",
  api_key: "",
});

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

function apply(value: TranslationConfig) {
  config.value = value;
  form.enabled = value.enabled;
  form.base_url = value.base_url;
  form.model = value.model;
  form.api_key = "";
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    apply(await services.admin.translationConfig());
  } catch (cause) {
    error.value = messageOf(cause, "翻译配置暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function save() {
  if (form.enabled && !form.api_key && !config.value?.has_key) {
    error.value = "首次启用翻译需要填写 API Key。";
    return;
  }
  saving.value = true;
  error.value = null;
  notice.value = null;
  try {
    const updated = await services.admin.updateTranslationConfig(
      {
        enabled: form.enabled,
        base_url: form.base_url.trim(),
        model: form.model.trim(),
        ...(form.api_key ? { api_key: form.api_key.trim() } : {}),
      },
      config.value?.etag ?? null,
    );
    apply(updated);
    notice.value = updated.enabled
      ? "翻译配置已保存；后续采集的新文章会进入标题+摘要翻译队列。"
      : "翻译配置已保存，当前保持英文。";
  } catch (cause) {
    error.value = messageOf(cause, "翻译配置保存失败。");
  } finally {
    saving.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">
          {{ isMockData ? "TRANSLATION · SIMULATED" : "TRANSLATION" }}
        </p>
        <h1>翻译设置</h1>
        <p>
          配置 OpenAI
          兼容的标题+摘要机器翻译。密钥只写不读，加密保存；未配置或关闭时文章保持英文。
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取翻译配置…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <form class="ui-panel translation-form" @submit.prevent="save">
      <label class="translation-toggle">
        <input v-model="form.enabled" type="checkbox" />
        <span>启用标题+摘要机器翻译</span>
      </label>

      <div class="ui-fields">
        <div class="ui-field">
          <label for="translation-base-url">服务基础地址</label>
          <input
            id="translation-base-url"
            v-model="form.base_url"
            class="ui-input"
            type="url"
            placeholder="https://api.example.com/v1"
            required
          />
        </div>
        <div class="ui-field">
          <label for="translation-model">模型名称</label>
          <input
            id="translation-model"
            v-model="form.model"
            class="ui-input"
            placeholder="model-name"
            required
          />
        </div>
        <div class="ui-field translation-form__key">
          <label for="translation-api-key">API Key（只写不读）</label>
          <input
            id="translation-api-key"
            v-model="form.api_key"
            class="ui-input"
            type="password"
            autocomplete="new-password"
            :placeholder="
              config?.has_key
                ? `已配置 ${config.key_hint ?? ''}，留空保留`
                : '首次配置必须填写'
            "
          />
          <small>
            更换服务地址时必须重新填写密钥；密钥不会出现在响应、日志或页面中。
          </small>
        </div>
      </div>

      <div class="translation-form__actions">
        <button
          class="ui-button ui-button--primary"
          type="submit"
          :disabled="saving"
        >
          {{ saving ? "正在保存…" : "保存翻译配置" }}
        </button>
        <span class="ui-note"
          >中文仅用于展示，不进入英文全文检索；译文标注“机器翻译”。</span
        >
      </div>
    </form>
  </section>
</template>

<style scoped>
.translation-form {
  max-width: 860px;
}
.translation-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 20px;
  font-weight: 650;
}
.translation-form__key {
  grid-column: 1 / -1;
}
.translation-form__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
  margin-top: 22px;
}
.translation-form__actions .ui-note {
  margin: 0;
}
</style>
