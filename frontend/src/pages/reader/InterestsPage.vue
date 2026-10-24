<script setup lang="ts">
import { onMounted, ref } from "vue";
import type { Topic } from "../../contracts/article";
import type { Interests } from "../../contracts/library";
import { services } from "../../services";

const topics = ref<Topic[]>([]);
const interests = ref<Interests | null>(null);
const selectedTopics = ref<string[]>([]);
const keywordText = ref("");
const etag = ref("");
const loading = ref(true);
const saving = ref(false);
const error = ref<string | null>(null);
const saved = ref<string | null>(null);

function parseKeywords(value: string): string[] {
  return [
    ...new Set(
      value
        .split(/[\n,，]/)
        .map((item) => item.trim())
        .filter(Boolean),
    ),
  ];
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    const [topicList, current] = await Promise.all([
      services.catalog.topics(),
      services.preferences.getInterests(),
    ]);
    topics.value = topicList;
    interests.value = current.data;
    selectedTopics.value = [...current.data.topics];
    keywordText.value = current.data.english_keywords.join("\n");
    etag.value = current.etag;
  } catch {
    error.value = "兴趣设置暂时无法加载。";
  } finally {
    loading.value = false;
  }
}

function toggleTopic(code: string) {
  selectedTopics.value = selectedTopics.value.includes(code)
    ? selectedTopics.value.filter((item) => item !== code)
    : [...selectedTopics.value, code];
}

async function save() {
  const keywords = parseKeywords(keywordText.value);
  const invalid = keywords.find((keyword) => /[\u3400-\u9fff]/.test(keyword));
  error.value = invalid
    ? `英文关键词“${invalid}”包含中文。系统不会自动翻译，请填写英文关键词。`
    : null;
  if (error.value) return;
  saving.value = true;
  saved.value = null;
  try {
    const result = await services.preferences.saveInterests(
      selectedTopics.value,
      keywords,
      etag.value,
    );
    interests.value = result.data;
    selectedTopics.value = [...result.data.topics];
    keywordText.value = result.data.english_keywords.join("\n");
    etag.value = result.etag;
    saved.value =
      "兴趣已保存；新设置将在下一轮推荐快照生成时采用，当前名单不会重排。";
  } catch {
    error.value = "兴趣保存失败。若另一标签页已更新，请重新加载后再比较。";
  } finally {
    saving.value = false;
  }
}

function skip() {
  // 首次设置允许跳过；本页通过空选择并保存体现可逆的冷启动默认值。
  selectedTopics.value = [];
  keywordText.value = "";
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">READING PREFERENCES</p>
        <h1>兴趣设置</h1>
        <p>
          主题与英文关键词共同描述关注方向。修改不重排已经生成的快照，也不把中文输入自动翻译成英文。
        </p>
      </div>
      <RouterLink class="ui-button" to="/me">返回我的</RouterLink>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在加载兴趣设置…</p>
    <div v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </div>
    <p v-if="saved" class="ui-state" role="status">{{ saved }}</p>

    <form v-if="interests" class="interests-layout" @submit.prevent="save">
      <div class="ui-panel">
        <h2>关注主题</h2>
        <p class="ui-note">
          主题名称来自当前主题词典版本 {{ interests.dictionary_version }}。
        </p>
        <div class="interest-topics">
          <label
            v-for="topic in topics"
            :key="topic.code"
            :class="{ 'is-selected': selectedTopics.includes(topic.code) }"
          >
            <input
              type="checkbox"
              :checked="selectedTopics.includes(topic.code)"
              @change="toggleTopic(topic.code)"
            />
            <span>{{ topic.label }}</span>
            <small>{{ topic.code }}</small>
          </label>
        </div>
      </div>

      <div class="ui-panel ui-fields">
        <div class="ui-field">
          <label for="interest-keywords">英文关键词</label>
          <textarea
            id="interest-keywords"
            v-model="keywordText"
            class="ui-textarea"
            rows="8"
            placeholder="tidal energy&#10;public library"
          ></textarea>
          <small
            >每行一个关键词，也可用英文逗号分隔。重复项会自动去重；中文输入不会被隐式翻译。</small
          >
        </div>
        <div class="ui-field">
          <span>当前词典</span>
          <p class="interest-dictionary">
            {{ interests.dictionary_version }} · revision
            {{ interests.revision }}
          </p>
        </div>
      </div>

      <footer class="interests-actions">
        <p class="ui-note">
          保存只更新个人兴趣。推荐生成、已读过滤和探索比例仍由服务端规则控制。
        </p>
        <div class="ui-actions">
          <button class="ui-button" type="button" @click="skip">
            清空并跳过
          </button>
          <button
            class="ui-button ui-button--primary"
            type="submit"
            :disabled="saving"
          >
            {{ saving ? "正在保存…" : "保存兴趣" }}
          </button>
        </div>
      </footer>
    </form>
  </section>
</template>

<style scoped>
.interests-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(280px, 0.8fr);
  gap: 20px;
}
.interests-layout h2 {
  margin-bottom: 8px;
  font-size: 1.1rem;
}
.interest-topics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
  margin-top: 20px;
}
.interest-topics label {
  display: grid;
  min-height: 96px;
  align-content: space-between;
  padding: 14px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.interest-topics label.is-selected {
  border-color: var(--color-accent);
  background: var(--color-info);
}
.interest-topics input {
  accent-color: var(--color-accent);
}
.interest-topics span {
  font-weight: 750;
}
.interest-topics small {
  color: var(--color-muted);
}
.interest-dictionary {
  margin: 0;
  padding: 12px 14px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  font-size: 0.86rem;
}
.interests-actions {
  display: flex;
  grid-column: 1 / -1;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding-top: 22px;
  border-top: 1px solid var(--color-line);
}
.interests-actions .ui-note {
  max-width: 620px;
  margin: 0;
}
@media (max-width: 800px) {
  .interests-layout {
    grid-template-columns: 1fr;
  }
}
</style>
