<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import {
  AccordionContent,
  AccordionHeader,
  AccordionItem,
  AccordionRoot,
  AccordionTrigger,
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui";
import {
  AlertCircle,
  ChevronDown,
  Info,
  RotateCcw,
  Send,
  Sparkles,
  X,
} from "@lucide/vue";
import type { ArticleDetail } from "../../contracts/article";
import type {
  AIClaim,
  AIRun,
  AIScenario,
  Conversation,
  ConversationTurn,
  ModelConfig,
} from "../../contracts/ai";
import { services } from "../../services";
import { isMockData } from "../../services/data-mode";
import { ReaderServiceError } from "../../services/types";

const props = defineProps<{ article: ArticleDetail; open: boolean }>();
const emit = defineEmits<{ "update:open": [open: boolean] }>();

const modelConfig = ref<ModelConfig | null>(null);
const run = ref<AIRun | null>(null);
const conversation = ref<Conversation | null>(null);
const turns = ref<ConversationTurn[]>([]);
const question = ref("");
const loading = ref(false);
const generating = ref(false);
const asking = ref(false);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const contextOpen = ref(false);
const confirmRegenerate = ref(false);
const thread = ref<HTMLElement | null>(null);
const demoScenarios = services.demo?.aiScenarios ?? [];
const aiScenario = ref<AIScenario>(services.demo?.getAIScenario() ?? "normal");
let loadedKey = "";

const displayVersion = computed(
  () =>
    props.article.content_versions.find(
      (version) => version.availability === "available",
    ) ?? props.article.content_versions[0],
);
const canAsk = computed(
  () => run.value?.availability === "available" && Boolean(modelConfig.value),
);
const conversationBusy = computed(
  () =>
    asking.value ||
    (conversation.value !== null && !conversation.value.can_ask),
);
const runPending = computed(
  () => run.value?.state === "queued" || run.value?.state === "running",
);
const resultWarnings = computed(() => run.value?.input.warnings ?? []);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

function formatDate(value: string | null): string {
  if (!value) return "未提供";
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(new Date(value));
}

function claimTypeLabel(type: AIClaim["type"]): string {
  return {
    article_statement: "原文陈述",
    author_opinion: "作者观点",
    model_explanation: "模型解释",
    model_inference: "模型推测",
  }[type];
}

function answerTypeLabel(type: string): string {
  return type === "article_statement"
    ? "原文陈述"
    : type === "model_inference"
      ? "模型推测"
      : "解释";
}

function close() {
  emit("update:open", false);
}

function onOpenChange(open: boolean) {
  if (!open) close();
}

function chooseScenario(event: Event) {
  aiScenario.value = (event.target as HTMLSelectElement).value as AIScenario;
  services.demo?.setAIScenario(aiScenario.value);
  notice.value = "已切换下次生成状态；当前结果不会被自动改写。";
}

async function loadConversation(current: AIRun) {
  conversation.value = await services.ai.getConversationForRun(current.run_id);
  turns.value = conversation.value
    ? await services.ai.listTurns(conversation.value.id)
    : [];
}

async function load(force = false) {
  const key = `${props.article.article_id}:${props.article.article_version_id}`;
  if (!force && loadedKey === key) return;
  loading.value = true;
  error.value = null;
  try {
    const [config, existing] = await Promise.all([
      services.ai.getModelConfig(),
      services.ai.getArticleRun(
        props.article.article_id,
        props.article.article_version_id,
      ),
    ]);
    modelConfig.value = config?.data ?? null;
    run.value = existing;
    conversation.value = null;
    turns.value = [];
    if (existing?.availability === "available") {
      await loadConversation(existing);
    }
    loadedKey = key;
  } catch {
    error.value = "AI 阅读助手暂时无法加载，正文仍可阅读。";
  } finally {
    loading.value = false;
  }
}

async function scrollToLatest() {
  await nextTick();
  thread.value?.scrollTo({
    top: thread.value.scrollHeight,
    behavior: "smooth",
  });
}

async function generate(mode: "reuse_or_create" | "regenerate") {
  confirmRegenerate.value = false;
  error.value = null;
  notice.value = null;
  if (!modelConfig.value) {
    error.value = "尚未配置个人模型服务。请先在“我的”中完成配置。";
    return;
  }
  generating.value = true;
  try {
    const result = await services.ai.generateExplanation(
      props.article.article_id,
      props.article.article_version_id,
      mode,
    );
    run.value = result;
    notice.value = result.reused
      ? "已读取此前保存的解读，没有发起新生成。"
      : isMockData
        ? "模拟解读已生成，内容为固定虚构示例。"
        : "解读已生成；结果来自你的个人模型配置。";
    if (result.availability === "available") {
      await loadConversation(result);
    } else {
      conversation.value = null;
      turns.value = [];
    }
    await scrollToLatest();
  } catch (cause) {
    error.value = messageOf(cause, "解读生成失败，已有结果保持不变。");
    await scrollToLatest();
  } finally {
    generating.value = false;
  }
}

async function refreshRun() {
  error.value = null;
  try {
    run.value = await services.ai.getArticleRun(
      props.article.article_id,
      props.article.article_version_id,
    );
    if (run.value?.availability === "available") {
      await loadConversation(run.value);
    }
  } catch (cause) {
    error.value = messageOf(cause, "任务状态暂时无法读取。");
  }
}

async function cancelCurrentRun() {
  if (!run.value) return;
  error.value = null;
  try {
    await services.ai.cancelRun(run.value.run_id);
    notice.value = "已提交取消意图；已发送的模型请求可能仍完成或产生用量。";
    await refreshRun();
  } catch (cause) {
    error.value = messageOf(cause, "取消任务失败。");
  }
}

async function send() {
  if (!run.value || !question.value.trim() || conversationBusy.value) return;
  error.value = null;
  notice.value = null;
  asking.value = true;
  await scrollToLatest();
  try {
    if (!conversation.value) {
      conversation.value = await services.ai.createConversation(
        run.value.run_id,
      );
    }
    await services.ai.ask(
      conversation.value.id,
      question.value,
      conversation.value.etag,
    );
    question.value = "";
    conversation.value = await services.ai.getConversationForRun(
      run.value.run_id,
    );
    turns.value = conversation.value
      ? await services.ai.listTurns(conversation.value.id)
      : [];
    await scrollToLatest();
  } catch (cause) {
    error.value = messageOf(
      cause,
      "问题提交失败；此前问题和回答保留，未自动重发。",
    );
  } finally {
    asking.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) void load();
  },
);

watch(
  () => props.article.article_id,
  () => {
    loadedKey = "";
    confirmRegenerate.value = false;
    contextOpen.value = false;
    if (props.open) void load(true);
  },
);
</script>

<template>
  <DialogRoot :open="open" @update:open="onOpenChange">
    <DialogPortal>
      <DialogOverlay class="assistant-overlay" />
      <DialogContent class="assistant-drawer">
        <DialogTitle class="reader-sr-only">AI 阅读助手</DialogTitle>
        <DialogDescription class="reader-sr-only">
          {{
            isMockData
              ? "基于当前虚构文章材料的阅读解读、引用与追问。所有内容均为模拟。"
              : "基于当前文章材料的阅读解读、引用与追问；结果由你的个人模型服务生成。"
          }}
        </DialogDescription>

        <header class="assistant-head">
          <div class="assistant-head__identity">
            <span class="assistant-head__mark" aria-hidden="true">
              <Sparkles :size="17" />
            </span>
            <div>
              <h2>AI 阅读助手</h2>
              <p>{{ article.title }}</p>
            </div>
          </div>
          <div class="assistant-head__actions">
            <button
              type="button"
              aria-label="阅读上下文"
              :aria-expanded="contextOpen"
              @click="contextOpen = !contextOpen"
            >
              <Info :size="17" aria-hidden="true" />
            </button>
            <button type="button" aria-label="关闭 AI 助手" @click="close">
              <X :size="18" aria-hidden="true" />
            </button>
          </div>
        </header>

        <section
          v-if="contextOpen"
          class="assistant-context"
          aria-label="阅读上下文"
        >
          <div class="assistant-context__row">
            <span>材料范围</span>
            <strong>{{
              run?.input.scope ?? displayVersion?.scope ?? "未提供"
            }}</strong>
          </div>
          <div class="assistant-context__row">
            <span>依据状态</span>
            <strong>{{
              run?.input.evidence_availability ?? "尚未生成"
            }}</strong>
          </div>
          <div class="assistant-context__row">
            <span>预计到期</span>
            <strong>{{ formatDate(run?.retention_until ?? null) }}</strong>
          </div>
          <div class="assistant-context__row">
            <span>模型配置</span>
            <strong>{{ modelConfig ? "已配置" : "未配置" }}</strong>
          </div>
          <div v-if="demoScenarios.length" class="assistant-context__scenario">
            <label for="ai-demo-scenario">模拟任务状态</label>
            <select
              id="ai-demo-scenario"
              :value="aiScenario"
              @change="chooseScenario"
            >
              <option
                v-for="scenario in demoScenarios"
                :key="scenario.id"
                :value="scenario.id"
              >
                {{ scenario.label }}
              </option>
            </select>
            <small>只影响下一次显式生成，不调用真实模型。</small>
          </div>
          <p class="assistant-context__note">
            引用仅来自获准材料；提问和旧回答不属于英文原文证据。
          </p>
        </section>

        <div ref="thread" class="assistant-thread" aria-live="polite">
          <p v-if="loading" class="chat-system-message" role="status">
            正在读取阅读上下文…
          </p>

          <div
            v-if="error"
            class="chat-system-message chat-system-message--error"
            role="alert"
          >
            <AlertCircle :size="15" aria-hidden="true" />
            <span>{{ error }}</span>
          </div>
          <p v-if="notice" class="chat-system-message" role="status">
            {{ notice }}
          </p>

          <template v-if="!loading">
            <article class="chat-message chat-message--assistant">
              <span class="chat-avatar" aria-hidden="true"
                ><Sparkles :size="14"
              /></span>
              <div class="chat-copy">
                <p class="chat-author">AI 阅读助手</p>

                <template v-if="!modelConfig">
                  <p>还没有配置个人模型服务。基础阅读、收藏和笔记仍然可用。</p>
                  <RouterLink class="chat-action" to="/settings/model">
                    配置个人模型
                  </RouterLink>
                </template>

                <template v-else-if="!run">
                  <p class="chat-lead">尚未生成解读</p>
                  <p>
                    打开面板不会自动调用模型。生成后会返回中文说明、英文引用和背景术语卡。
                  </p>
                  <div class="chat-message__actions">
                    <button
                      class="chat-action chat-action--primary"
                      type="button"
                      :disabled="generating"
                      @click="generate('reuse_or_create')"
                    >
                      {{
                        generating
                          ? "正在生成…"
                          : isMockData
                            ? "生成模拟解读"
                            : "生成解读"
                      }}
                    </button>
                  </div>
                </template>

                <template v-else>
                  <div class="chat-result-meta">
                    <span class="ui-badge">机器生成</span>
                    <span class="ui-badge ui-badge--muted">
                      {{ run.quality_status }}
                    </span>
                    <span
                      v-if="run.availability === 'expired'"
                      class="ui-badge"
                    >
                      已到期清理
                    </span>
                  </div>

                  <div
                    v-if="run.availability === 'expired'"
                    class="chat-status"
                  >
                    <p class="chat-lead">解读已到期清理</p>
                    <p>
                      问题、回答和私有引用不再展示；收藏与个人笔记保留。只有主动重新生成才可能产生新的真实用量。
                    </p>
                  </div>

                  <div v-else-if="runPending" class="chat-status">
                    <p class="chat-lead">
                      {{ run.state === "queued" ? "任务排队中" : "正在生成" }}
                    </p>
                    <p>
                      {{
                        isMockData
                          ? "不编造进度百分比；固定模拟任务不会自动推进。"
                          : "任务由服务端执行；可刷新状态或申请取消。"
                      }}
                    </p>
                    <button
                      class="chat-action"
                      type="button"
                      @click="refreshRun"
                    >
                      刷新任务状态
                    </button>
                    <button
                      class="chat-action"
                      type="button"
                      @click="cancelCurrentRun"
                    >
                      申请取消
                    </button>
                  </div>

                  <template v-else-if="run.state === 'succeeded'">
                    <p v-if="run.reused" class="chat-result-note">
                      已复用保存结果，没有发起新生成。
                    </p>
                    <p v-if="run.input.truncated" class="chat-warning">
                      材料经过裁剪，未发送全文。
                    </p>
                    <p
                      v-if="run.input.evidence_availability === 'unavailable'"
                      class="chat-warning"
                    >
                      原依据暂不可定位，旧引用不能作为有效原文证据。
                    </p>
                    <p
                      v-if="run.quality_status === 'insufficient_input'"
                      class="chat-warning"
                    >
                      材料不足，仅能依据摘要或有限片段。
                    </p>
                    <p v-if="resultWarnings.length" class="chat-result-note">
                      {{
                        resultWarnings
                          .map((warning) => warning.message)
                          .join(" ")
                      }}
                    </p>

                    <section
                      v-for="claim in run.claims"
                      :key="claim.claim_id"
                      class="chat-claim"
                    >
                      <p class="chat-claim__type">
                        {{ claimTypeLabel(claim.type) }}
                      </p>
                      <p>{{ claim.text }}</p>
                      <blockquote
                        v-for="citation in claim.citations"
                        :key="citation.segment_key"
                        class="chat-citation"
                      >
                        <p>{{ citation.quote }}</p>
                        <span>
                          {{
                            citation.validation_status === "text_match"
                              ? "英文原文可定位"
                              : "引用未匹配，不可作为有效依据"
                          }}
                        </span>
                      </blockquote>
                    </section>
                    <p v-if="!run.claims.length" class="chat-result-note">
                      本次结果没有可展示的结论。
                    </p>

                    <AccordionRoot
                      v-if="run.terms.length"
                      class="chat-terms"
                      type="multiple"
                    >
                      <AccordionItem
                        v-for="term in run.terms"
                        :key="term.term"
                        :value="term.term"
                        class="chat-term"
                      >
                        <AccordionHeader>
                          <AccordionTrigger class="chat-term__trigger">
                            <span>{{ term.term }}</span>
                            <ChevronDown :size="15" aria-hidden="true" />
                          </AccordionTrigger>
                        </AccordionHeader>
                        <AccordionContent class="chat-term__content">
                          <p>{{ term.plain_explanation }}</p>
                          <p v-if="term.example">{{ term.example }}</p>
                          <p>
                            {{
                              term.basis_type === "article_derived"
                                ? "来自文章材料"
                                : "模型知识 · 未外部核验"
                            }}
                          </p>
                          <p v-if="term.uncertainty">{{ term.uncertainty }}</p>
                        </AccordionContent>
                      </AccordionItem>
                    </AccordionRoot>
                  </template>

                  <p v-else class="chat-status">
                    当前状态：{{ run.state }}。已有结果不会被覆盖。
                  </p>

                  <div class="chat-message__actions">
                    <button
                      v-if="modelConfig"
                      class="chat-action"
                      type="button"
                      :disabled="generating"
                      @click="confirmRegenerate = true"
                    >
                      <RotateCcw :size="14" aria-hidden="true" />
                      重新生成
                    </button>
                  </div>

                  <div v-if="confirmRegenerate" class="chat-confirm">
                    <p>
                      重新生成会创建新结果，不覆盖旧对话；可能新增模型用量。
                    </p>
                    <div>
                      <button type="button" @click="confirmRegenerate = false">
                        取消
                      </button>
                      <button type="button" @click="generate('regenerate')">
                        确认重新生成
                      </button>
                    </div>
                  </div>
                </template>
              </div>
            </article>

            <template v-for="turn in turns" :key="turn.id">
              <div v-if="turn.question" class="chat-message chat-message--user">
                <p>{{ turn.question }}</p>
              </div>
              <article
                v-if="turn.run"
                class="chat-message chat-message--assistant"
              >
                <span class="chat-avatar" aria-hidden="true"
                  ><Sparkles :size="14"
                /></span>
                <div class="chat-copy">
                  <p class="chat-author">AI 阅读助手</p>
                  <template v-if="turn.run.answer_blocks.length">
                    <section
                      v-for="(block, index) in turn.run.answer_blocks"
                      :key="index"
                      class="chat-claim"
                    >
                      <p class="chat-claim__type">
                        {{ answerTypeLabel(block.type) }}
                      </p>
                      <p>{{ block.text }}</p>
                      <blockquote
                        v-for="citation in block.citations"
                        :key="citation.segment_key"
                        class="chat-citation"
                      >
                        <p>{{ citation.quote }}</p>
                      </blockquote>
                    </section>
                  </template>
                  <p v-else class="chat-result-note">本轮没有可展示回答。</p>
                </div>
              </article>
            </template>

            <div v-if="asking" class="chat-system-message" role="status">
              正在组织回答…
            </div>
          </template>
        </div>

        <form class="assistant-composer" @submit.prevent="send">
          <div v-if="canAsk && !turns.length" class="composer-suggestions">
            <button type="button" @click="question = '研究实际测量了什么？'">
              研究实际测量了什么？
            </button>
            <button
              type="button"
              @click="question = '哪些结论只来自模型推断？'"
            >
              哪些结论只来自模型推断？
            </button>
          </div>
          <div class="composer-box">
            <label class="reader-sr-only" for="followup-question"
              >追问内容</label
            >
            <textarea
              id="followup-question"
              v-model="question"
              rows="2"
              maxlength="500"
              :placeholder="
                canAsk ? '围绕本文继续提问…' : '生成解读后可以继续追问'
              "
              :disabled="!canAsk || conversationBusy"
            />
            <button
              type="submit"
              :disabled="conversationBusy || !canAsk || !question.trim()"
              aria-label="发送问题"
            >
              <Send :size="17" aria-hidden="true" />
            </button>
          </div>
          <p class="composer-note">
            基于当前文章材料 · 可能产生用量 · 对话随根解读一起到期
          </p>
        </form>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

<style scoped>
.assistant-overlay {
  position: fixed;
  z-index: 70;
  inset: 0;
  background: rgb(7 22 32 / 26%);
  backdrop-filter: blur(1.5px);
}
.assistant-drawer {
  position: fixed;
  z-index: 71;
  right: 22px;
  bottom: 22px;
  display: flex;
  width: min(440px, calc(100vw - 32px));
  height: min(720px, calc(100dvh - 44px));
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--color-line);
  border-radius: 14px;
  background: var(--color-surface);
  box-shadow: 0 28px 80px rgb(5 20 30 / 28%);
  outline: none;
}
.assistant-head {
  display: flex;
  min-height: 62px;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--color-line);
}
.assistant-head__identity {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 10px;
}
.assistant-head__mark,
.chat-avatar {
  display: inline-grid;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  place-items: center;
  border-radius: 50%;
  background: var(--color-info);
  color: var(--color-accent);
}
.assistant-head__identity > div {
  min-width: 0;
}
.assistant-head h2 {
  margin: 0;
  font-size: 0.9rem;
}
.assistant-head p {
  margin: 2px 0 0;
  overflow: hidden;
  color: var(--color-muted);
  font-size: 0.68rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.assistant-head__actions {
  display: flex;
  gap: 2px;
}
.assistant-head__actions button {
  display: inline-grid;
  width: 32px;
  height: 32px;
  padding: 0;
  place-items: center;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--color-muted);
}
.assistant-head__actions button:hover {
  background: var(--color-info);
  color: var(--color-accent);
}
.assistant-context {
  display: grid;
  gap: 8px;
  padding: 14px;
  border-bottom: 1px solid var(--color-line);
  background: var(--color-canvas);
}
.assistant-context__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 0.72rem;
}
.assistant-context__row span {
  color: var(--color-muted);
}
.assistant-context__row strong {
  font-weight: 650;
}
.assistant-context__scenario {
  display: grid;
  gap: 5px;
  margin-top: 4px;
  padding-top: 9px;
  border-top: 1px solid var(--color-line);
}
.assistant-context__scenario label {
  font-size: 0.7rem;
  font-weight: 700;
}
.assistant-context__scenario select {
  width: 100%;
  height: 32px;
  padding: 5px 8px;
  border: 1px solid var(--color-line);
  border-radius: 4px;
  background: var(--color-surface);
  font-size: 0.75rem;
}
.assistant-context__scenario small,
.assistant-context__note {
  color: var(--color-muted);
  font-size: 0.65rem;
  line-height: 1.5;
}
.assistant-context__note {
  margin: 3px 0 0;
}
.assistant-thread {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
  gap: 18px;
  overflow-y: auto;
  padding: 18px 16px 22px;
  scroll-behavior: smooth;
}
.chat-message {
  display: grid;
  gap: 9px;
}
.chat-message--assistant {
  grid-template-columns: 30px minmax(0, 1fr);
  align-items: start;
}
.chat-copy {
  min-width: 0;
  font-size: 0.84rem;
  line-height: 1.68;
}
.chat-author {
  margin: 0 0 7px;
  color: var(--color-muted);
  font-size: 0.67rem;
  font-weight: 700;
}
.chat-lead {
  font-weight: 700;
}
.chat-copy > p {
  margin: 0 0 10px;
}
.chat-result-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-bottom: 12px;
}
.chat-message--user {
  justify-items: end;
  padding-left: 42px;
}
.chat-message--user p {
  max-width: 88%;
  margin: 0;
  padding: 9px 12px;
  border-radius: 12px 12px 3px 12px;
  background: var(--color-ink);
  color: var(--color-surface);
  font-size: 0.82rem;
  line-height: 1.6;
}
.chat-system-message {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 0;
  padding: 10px 12px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-muted);
  font-size: 0.78rem;
  line-height: 1.55;
}
.chat-system-message--error {
  border-left-color: #a43e3e;
  background: #fbf1f0;
  color: #8d3030;
}
.chat-status {
  margin-bottom: 8px;
  padding: 12px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-muted);
  font-size: 0.78rem;
}
.chat-status p {
  margin-bottom: 7px;
}
.chat-warning {
  padding: 8px 10px;
  border-left: 2px solid #a57427;
  background: #fbf7ed;
  color: var(--color-muted);
  font-size: 0.74rem;
}
.chat-result-note {
  color: var(--color-muted);
  font-size: 0.74rem;
}
.chat-claim {
  margin: 0 0 16px;
  padding-top: 12px;
  border-top: 1px solid var(--color-line);
}
.chat-claim p {
  margin: 0 0 8px;
}
.chat-claim__type {
  color: var(--color-accent);
  font-size: 0.66rem;
  font-weight: 750;
  letter-spacing: 0.06em;
}
.chat-citation {
  margin: 8px 0;
  padding: 9px 11px;
  border-left: 2px solid var(--color-line);
  background: var(--color-canvas);
  color: var(--color-muted);
  font-family: var(--font-reading);
  font-size: 0.78rem;
}
.chat-citation p {
  margin: 0 0 4px;
}
.chat-citation span {
  font-family: var(--font-ui);
  font-size: 0.64rem;
}
.chat-terms {
  margin: 8px 0 14px;
  border-top: 1px solid var(--color-line);
}
.chat-term {
  border-bottom: 1px solid var(--color-line);
}
.chat-term__trigger {
  display: flex;
  width: 100%;
  min-height: 38px;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 0;
  border: 0;
  background: transparent;
  color: var(--color-ink);
  font-size: 0.78rem;
  font-weight: 700;
  text-align: left;
}
.chat-term__trigger svg {
  transition: transform 0.2s ease;
}
.chat-term__trigger[data-state="open"] svg {
  transform: rotate(180deg);
}
.chat-term__content {
  padding-bottom: 12px;
  color: var(--color-muted);
  font-size: 0.77rem;
  line-height: 1.65;
}
.chat-term__content p {
  margin: 0 0 6px;
}
.chat-message__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}
.chat-action {
  display: inline-flex;
  min-height: 32px;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border: 1px solid var(--color-line);
  border-radius: 4px;
  background: var(--color-surface);
  color: var(--color-accent);
  font-size: 0.74rem;
  font-weight: 700;
  text-decoration: none;
}
.chat-action:hover:not(:disabled) {
  border-color: var(--color-accent);
}
.chat-action--primary {
  border-color: var(--color-accent);
  background: var(--color-accent);
  color: var(--color-surface);
}
.chat-confirm {
  margin-top: 10px;
  padding: 10px;
  border: 1px solid #a57427;
  background: #fbf7ed;
}
.chat-confirm p {
  margin-bottom: 8px;
  color: var(--color-muted);
  font-size: 0.72rem;
}
.chat-confirm > div {
  display: flex;
  gap: 8px;
}
.chat-confirm button {
  padding: 4px 8px;
  border: 1px solid var(--color-line);
  border-radius: 4px;
  background: var(--color-surface);
  font-size: 0.7rem;
}
.assistant-composer {
  padding: 10px 14px 12px;
  border-top: 1px solid var(--color-line);
  background: var(--color-surface);
}
.composer-suggestions {
  display: flex;
  gap: 5px;
  overflow-x: auto;
  margin-bottom: 7px;
  padding-bottom: 2px;
  scrollbar-width: thin;
}
.composer-suggestions button {
  flex-shrink: 0;
  padding: 5px 8px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: var(--color-canvas);
  color: var(--color-muted);
  font-size: 0.66rem;
}
.composer-box {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 34px;
  align-items: end;
  gap: 8px;
  padding: 8px 8px 8px 11px;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  background: var(--color-canvas);
}
.composer-box textarea {
  width: 100%;
  min-height: 36px;
  max-height: 110px;
  padding: 4px 0;
  border: 0;
  background: transparent;
  font-size: 0.8rem;
  line-height: 1.5;
  resize: none;
}
.composer-box textarea:focus {
  outline: none;
}
.composer-box > button {
  display: inline-grid;
  width: 34px;
  height: 34px;
  padding: 0;
  place-items: center;
  border: 0;
  border-radius: 8px;
  background: var(--color-accent);
  color: var(--color-surface);
}
.composer-box > button:disabled {
  background: var(--color-line);
  color: var(--color-muted);
}
.composer-note {
  margin: 6px 0 0;
  color: var(--color-muted);
  font-size: 0.61rem;
  text-align: center;
}
@media (max-width: 640px) {
  .assistant-drawer {
    right: 0;
    bottom: 0;
    width: 100%;
    height: 100dvh;
    border: 0;
    border-radius: 0;
  }
  .assistant-head {
    min-height: 58px;
    padding-top: max(10px, env(safe-area-inset-top));
  }
  .assistant-composer {
    padding-bottom: max(12px, env(safe-area-inset-bottom));
  }
}
</style>
