<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import AppDialog from "../../components/AppDialog.vue";
import type { ArticleDetail } from "../../contracts/article";
import type {
  AIClaim,
  AIRun,
  AIScenario,
  Conversation,
  ConversationTurn,
  ModelConfig,
} from "../../contracts/ai";
import type { Note } from "../../contracts/library";
import { useUnsavedGuard } from "../common/use-unsaved-guard";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";

const props = defineProps<{
  article: ArticleDetail;
  initialPanel?: "analysis" | "terms" | "note" | "info";
}>();
const emit = defineEmits<{ "update:panel": [panel: string] }>();
type Panel = "analysis" | "terms" | "note" | "info";
const panel = ref<Panel>(props.initialPanel ?? "analysis");
const modelConfig = ref<ModelConfig | null>(null);
const run = ref<AIRun | null>(null);
const conversation = ref<Conversation | null>(null);
const turns = ref<ConversationTurn[]>([]);
const note = ref<Note | null>(null);
const noteBody = ref("");
const noteSavedBody = ref("");
const serverNoteBody = ref<string | null>(null);
const noteEtag = ref<string | null>(null);
const question = ref("");
const loading = ref(true);
const generating = ref(false);
const asking = ref(false);
const savingNote = ref(false);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const regenerateDialog = ref(false);
const deleteNoteDialog = ref(false);
const demoScenarios = services.demo?.aiScenarios ?? [];
const aiScenario = ref<AIScenario>(services.demo?.getAIScenario() ?? "normal");

const panels: { id: Panel; label: string }[] = [
  { id: "analysis", label: "AI 解读" },
  { id: "terms", label: "背景术语" },
  { id: "note", label: "我的笔记" },
  { id: "info", label: "材料范围" },
];

const displayVersion = computed(
  () =>
    props.article.content_versions.find(
      (version) => version.availability === "available",
    ) ?? props.article.content_versions[0],
);
const noteDirty = computed(() => noteBody.value !== noteSavedBody.value);
const {
  dialogOpen: leaveDialogOpen,
  confirmLeave,
  cancelLeave,
} = useUnsavedGuard(() => noteDirty.value);
const conversationBusy = computed(
  () =>
    asking.value ||
    (conversation.value !== null && !conversation.value.can_ask),
);
const canAsk = computed(
  () => run.value?.availability === "available" && Boolean(modelConfig.value),
);
const runPending = computed(
  () => run.value?.state === "queued" || run.value?.state === "running",
);

function chooseScenario(event: Event) {
  const value = (event.target as HTMLSelectElement).value as AIScenario;
  aiScenario.value = value;
  services.demo?.setAIScenario(value);
  notice.value = "已切换下次生成的模拟状态；当前已展示结果不会被自动改写。";
}

async function refreshRun() {
  const current = await services.ai.getArticleRun(
    props.article.article_id,
    props.article.article_version_id,
  );
  run.value = current;
  if (current?.availability === "available") await loadConversation(current);
}

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

function setPanel(next: Panel) {
  panel.value = next;
  emit("update:panel", next);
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

async function loadConversation(current: AIRun) {
  conversation.value = await services.ai.getConversationForRun(current.run_id);
  turns.value = conversation.value
    ? await services.ai.listTurns(conversation.value.id)
    : [];
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    const [config, existing, currentNote] = await Promise.all([
      services.ai.getModelConfig(),
      services.ai.getArticleRun(
        props.article.article_id,
        props.article.article_version_id,
      ),
      services.library.getNote(props.article.article_id),
    ]);
    modelConfig.value = config?.data ?? null;
    run.value = existing;
    note.value = currentNote;
    noteEtag.value = currentNote?.etag ?? null;
    noteBody.value = currentNote?.body ?? "";
    noteSavedBody.value = noteBody.value;
    if (existing?.availability === "available")
      await loadConversation(existing);
  } catch {
    error.value = "阅读辅助暂时无法加载；正文仍可阅读。";
  } finally {
    loading.value = false;
  }
}

async function generate(mode: "reuse_or_create" | "regenerate") {
  regenerateDialog.value = false;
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
      ? "已读取此前保存的模拟解读；本次没有生成新内容。"
      : "模拟解读已生成。内容为固定虚构示例，不代表真实模型或新闻分析。";
    if (result.availability === "available") await loadConversation(result);
    else {
      conversation.value = null;
      turns.value = [];
    }
    setPanel("analysis");
  } catch (cause) {
    error.value = messageOf(cause, "解读生成失败；已有内容保持不变。");
  } finally {
    generating.value = false;
  }
}

async function send() {
  if (!run.value || !question.value.trim()) return;
  error.value = null;
  notice.value = null;
  asking.value = true;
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
    notice.value = "模拟回答已生成，并与根解读共用同一下次到期时间。";
  } catch (cause) {
    error.value = messageOf(
      cause,
      "问题提交失败；此前问题和回答保留，未自动重发。",
    );
  } finally {
    asking.value = false;
  }
}

async function saveNote() {
  if (savingNote.value) return;
  error.value = null;
  notice.value = null;
  savingNote.value = true;
  try {
    const saved = await services.library.saveNote(
      props.article.article_id,
      noteBody.value,
      noteEtag.value,
    );
    note.value = saved;
    noteEtag.value = saved.etag;
    noteSavedBody.value = noteBody.value;
    serverNoteBody.value = null;
    notice.value = "笔记已保存。内容只属于当前模拟账号。";
  } catch (cause) {
    if (cause instanceof ReaderServiceError && cause.status === 412) {
      const latest = await services.library.getNote(props.article.article_id);
      serverNoteBody.value = latest?.body ?? "";
      error.value =
        "笔记版本冲突：另一标签页已保存新版本。你的草稿仍保留，可先比较，再决定是否覆盖。";
    } else {
      error.value = messageOf(cause, "笔记保存失败，草稿仍保留。");
    }
  } finally {
    savingNote.value = false;
  }
}

function adoptServerNote() {
  if (serverNoteBody.value === null) return;
  noteBody.value = serverNoteBody.value;
  noteSavedBody.value = serverNoteBody.value;
  void services.library.getNote(props.article.article_id).then((latest) => {
    note.value = latest;
    noteEtag.value = latest?.etag ?? null;
    serverNoteBody.value = null;
    error.value = null;
  });
}

async function removeNote() {
  if (!note.value || !noteEtag.value) return;
  try {
    const deleted = await services.library.deleteNote(
      props.article.article_id,
      noteEtag.value,
    );
    note.value = deleted;
    noteEtag.value = deleted.etag;
    noteBody.value = "";
    noteSavedBody.value = "";
    deleteNoteDialog.value = false;
    notice.value = "笔记已删除。收藏、已读和历史保持不变。";
  } catch (cause) {
    deleteNoteDialog.value = false;
    error.value = messageOf(cause, "笔记删除失败。");
  }
}

onMounted(load);
</script>

<template>
  <section class="assist" aria-label="阅读辅助">
    <div class="assist__tabs" role="tablist" aria-label="阅读辅助面板">
      <button
        v-for="item in panels"
        :key="item.id"
        type="button"
        role="tab"
        :aria-selected="panel === item.id"
        @click="setPanel(item.id)"
      >
        {{ item.label }}
      </button>
    </div>

    <p v-if="loading" class="ui-state" role="status">正在加载阅读辅助…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <div v-if="panel === 'analysis'" class="assist__panel">
      <div v-if="demoScenarios.length" class="ui-field assist__scenario">
        <label for="ai-demo-scenario">模拟任务状态（开发演示）</label>
        <select
          id="ai-demo-scenario"
          class="ui-select"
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
        <small>只影响下一次显式生成；不会调用真实模型。</small>
      </div>

      <div v-if="!modelConfig" class="assist__notice">
        <p class="ui-eyebrow">MODEL REQUIRED</p>
        <h2>尚未配置个人模型服务</h2>
        <p>
          基础阅读、收藏与笔记不受影响。生成解读和追问前，需要先保存自己的模拟模型配置。
        </p>
        <RouterLink class="ui-button" to="/settings/model"
          >配置个人模型</RouterLink
        >
      </div>

      <div v-if="run" class="assist__run">
        <div class="assist__run-head">
          <span class="ui-badge">
            {{ run.state === "succeeded" ? "机器生成" : run.state }}
          </span>
          <span class="ui-badge ui-badge--muted">{{ run.quality_status }}</span>
          <span v-if="run.availability === 'expired'" class="ui-badge"
            >已到期清理</span
          >
        </div>

        <div v-if="run.availability === 'expired'" class="assist__notice">
          <h2>解读已到期清理</h2>
          <p>
            问题、回答和私有引用不再展示；收藏与个人笔记保留。只有你主动重新生成才可能产生新的真实用量。
          </p>
        </div>

        <div v-else-if="runPending" class="assist__notice">
          <h2>
            {{ run.state === "queued" ? "任务排队中" : "正在生成" }}
          </h2>
          <p>
            不编造进度百分比。固定模拟任务不会自动推进；刷新只重新读取当前状态。
          </p>
          <button class="ui-button" type="button" @click="refreshRun">
            刷新任务状态
          </button>
        </div>

        <template v-else-if="run.state === 'succeeded'">
          <p v-if="run.reused" class="ui-note">
            已复用保存结果，没有发起新生成。
          </p>
          <dl class="assist__facts">
            <div>
              <dt>输入范围</dt>
              <dd>{{ run.input.scope }}</dd>
            </div>
            <div>
              <dt>依据状态</dt>
              <dd>{{ run.input.evidence_availability }}</dd>
            </div>
            <div>
              <dt>预计到期</dt>
              <dd>{{ formatDate(run.retention_until) }}</dd>
            </div>
          </dl>
          <p v-if="run.input.truncated" class="assist__warning">
            材料经过裁剪；未发送全文。界面仍按实际输入范围展示。
          </p>
          <p
            v-if="run.input.evidence_availability === 'unavailable'"
            class="assist__warning"
          >
            原依据暂不可定位。旧引用不会从当前网页重新拼接，也不能作为有效原文证据。
          </p>
          <p
            v-if="run.quality_status === 'insufficient_input'"
            class="assist__warning"
          >
            材料不足：仅能依据摘要或有限片段，不把结果标成完整正文解读。
          </p>
          <p v-if="run.input.warnings.length" class="ui-note">
            {{ run.input.warnings.map((warning) => warning.message).join(" ") }}
          </p>
          <article
            v-for="claim in run.claims"
            :key="claim.claim_id"
            class="assist__claim"
          >
            <span>{{ claimTypeLabel(claim.type) }}</span>
            <p>{{ claim.text }}</p>
            <blockquote
              v-for="citation in claim.citations"
              :key="citation.segment_key"
            >
              <p>{{ citation.quote }}</p>
              <small>
                {{
                  citation.validation_status === "text_match"
                    ? "英文原文可定位"
                    : "引用未匹配，不可作为有效依据"
                }}
              </small>
            </blockquote>
          </article>
          <p v-if="!run.claims.length" class="ui-note">
            本次结果没有可展示的结论。
          </p>

          <section v-if="run.availability === 'available'" class="conversation">
            <h2>围绕本文提问</h2>
            <p class="ui-note">
              使用本人模型配置；真实接入时可能产生用量。建议问题只填入输入框，不自动发送。
            </p>
            <div class="conversation__suggestions">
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
            <div class="conversation__thread">
              <article
                v-for="turn in turns"
                :key="turn.id"
                class="conversation__turn"
              >
                <p class="conversation__question">你：{{ turn.question }}</p>
                <template v-if="turn.run?.answer_blocks.length">
                  <div
                    v-for="(block, index) in turn.run.answer_blocks"
                    :key="index"
                    class="conversation__answer"
                  >
                    <span>{{
                      block.type === "article_statement"
                        ? "原文陈述"
                        : block.type === "model_inference"
                          ? "模型推测"
                          : "解释"
                    }}</span>
                    <p>{{ block.text }}</p>
                    <blockquote
                      v-for="citation in block.citations"
                      :key="citation.segment_key"
                    >
                      {{ citation.quote }}
                    </blockquote>
                  </div>
                </template>
                <p v-else-if="turn.run" class="ui-note">本轮没有可展示回答。</p>
              </article>
              <p v-if="!turns.length" class="ui-note">
                还没有追问。对话会与根解读一起到期。
              </p>
            </div>
            <form class="conversation__form" @submit.prevent="send">
              <label class="reader-sr-only" for="followup-question"
                >追问内容</label
              >
              <textarea
                id="followup-question"
                v-model="question"
                class="ui-textarea"
                rows="3"
                maxlength="500"
                placeholder="围绕本文继续提问…"
              />
              <div class="ui-actions">
                <span class="ui-note">1 次显式提交 · 可能新增用量</span>
                <button
                  class="ui-button ui-button--primary"
                  type="submit"
                  :disabled="conversationBusy || !canAsk || !question.trim()"
                >
                  {{ asking ? "正在生成…" : "发送问题" }}
                </button>
              </div>
            </form>
          </section>
        </template>

        <p v-else class="ui-state">
          当前状态：{{ run.state }}。已有结果不会被覆盖。
        </p>
      </div>

      <div v-if="!run" class="assist__notice">
        <p class="ui-eyebrow">NOT GENERATED</p>
        <h2>尚未生成解读</h2>
        <p>
          打开文章不会自动调用模型。生成后将返回中文说明、英文引用与背景术语卡。
        </p>
      </div>

      <div class="ui-actions assist__generate">
        <button
          class="ui-button ui-button--primary"
          type="button"
          :disabled="generating || !modelConfig"
          @click="generate('reuse_or_create')"
        >
          {{
            generating ? "正在生成…" : run ? "复用或生成解读" : "生成模拟解读"
          }}
        </button>
        <button
          v-if="run"
          class="ui-button"
          type="button"
          :disabled="generating || !modelConfig"
          @click="regenerateDialog = true"
        >
          重新生成
        </button>
      </div>
    </div>

    <div v-else-if="panel === 'terms'" class="assist__panel">
      <div v-if="run?.terms.length" class="term-list">
        <article v-for="term in run.terms" :key="term.term" class="term-card">
          <h2>{{ term.term }}</h2>
          <p>{{ term.plain_explanation }}</p>
          <p v-if="term.example" class="term-card__example">
            {{ term.example }}
          </p>
          <p class="ui-meta">
            <span>{{
              term.basis_type === "article_derived"
                ? "来自文章材料"
                : "模型知识 · 未外部核验"
            }}</span>
          </p>
          <p v-if="term.uncertainty" class="ui-note">{{ term.uncertainty }}</p>
        </article>
      </div>
      <p v-else class="ui-note">
        当前没有可用的术语卡片。术语与解读在同次生成中返回，切换此页签不会调用模型。
      </p>
    </div>

    <div v-else-if="panel === 'note'" class="assist__panel">
      <p class="ui-note">
        笔记只属于当前账号，不会被当作原文证据，也不会由 AI 自动改写。
      </p>
      <p v-if="note?.status === 'deleted'" class="ui-state">
        这篇笔记已删除。可直接写下新内容，由你主动重建。
      </p>
      <div class="ui-field">
        <label for="article-note">我的理解与疑问</label>
        <textarea
          id="article-note"
          v-model="noteBody"
          class="ui-textarea"
          rows="10"
          placeholder="写下自己的理解、疑问或判断变化…"
        />
        <small>最多 20,000 字符。保存成功以服务返回的新版本为准。</small>
      </div>
      <div v-if="serverNoteBody !== null" class="note-conflict">
        <p class="ui-eyebrow">SERVER VERSION</p>
        <p>{{ serverNoteBody || "服务器版本为空。" }}</p>
        <button class="ui-button" type="button" @click="adoptServerNote">
          用服务器版本替换草稿
        </button>
      </div>
      <div class="ui-actions">
        <button
          class="ui-button ui-button--primary"
          type="button"
          :disabled="savingNote || !noteBody.trim() || !noteDirty"
          @click="saveNote"
        >
          {{ savingNote ? "正在保存…" : "保存笔记" }}
        </button>
        <button
          v-if="note?.status === 'active'"
          class="ui-link-button"
          type="button"
          @click="deleteNoteDialog = true"
        >
          删除笔记
        </button>
        <span v-if="noteDirty" class="ui-note">有未保存修改</span>
      </div>
    </div>

    <div v-else class="assist__panel">
      <p class="ui-eyebrow">MATERIAL SCOPE</p>
      <h2>本次材料范围</h2>
      <dl class="assist__facts">
        <div>
          <dt>正文版本</dt>
          <dd>{{ displayVersion?.scope ?? "未提供" }}</dd>
        </div>
        <div>
          <dt>可用状态</dt>
          <dd>{{ displayVersion?.availability ?? "不可用" }}</dd>
        </div>
        <div>
          <dt>保留到期</dt>
          <dd>{{ formatDate(displayVersion?.retention_until ?? null) }}</dd>
        </div>
      </dl>
      <p class="ui-note">
        引用仅来自获准展示的材料；用户问题与旧 AI
        回答不属于英文原文证据。个人笔记不会发送给模型。真实模型与数据库仍未接入。
      </p>
    </div>

    <AppDialog
      :open="regenerateDialog"
      title="重新生成解读"
      @close="regenerateDialog = false"
    >
      <p>
        重新生成会创建新的模拟结果，不覆盖旧对话。真实接入时可能新增模型用量，需由你明确确认。
      </p>
      <div class="ui-actions">
        <button
          class="ui-button"
          type="button"
          @click="regenerateDialog = false"
        >
          取消
        </button>
        <button
          class="ui-button ui-button--primary"
          type="button"
          @click="generate('regenerate')"
        >
          确认重新生成
        </button>
      </div>
    </AppDialog>

    <AppDialog
      :open="deleteNoteDialog"
      title="删除笔记"
      @close="deleteNoteDialog = false"
    >
      <p>
        删除后正文清空，收藏、已读与历史保留。旧页面不能静默复活已删除内容。
      </p>
      <div class="ui-actions">
        <button
          class="ui-button"
          type="button"
          @click="deleteNoteDialog = false"
        >
          取消
        </button>
        <button
          class="ui-button ui-button--danger"
          type="button"
          @click="removeNote"
        >
          确认删除
        </button>
      </div>
    </AppDialog>

    <AppDialog
      :open="leaveDialogOpen"
      title="笔记尚未保存"
      @close="cancelLeave"
    >
      <p>
        当前笔记有未保存修改。离开后这些修改不会自动保存，也不会写入浏览器存储。
      </p>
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
.assist {
  min-width: 0;
}
.assist__tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--color-line);
}
.assist__tabs button {
  min-height: 40px;
  padding: 6px 0 10px;
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--color-muted);
  font-size: 0.78rem;
  font-weight: 750;
}
.assist__tabs button[aria-selected="true"] {
  border-bottom-color: var(--color-accent);
  color: var(--color-accent);
}
.assist__panel {
  display: grid;
  gap: 18px;
}
.assist__notice {
  padding: 18px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
}
.assist__notice h2 {
  margin-bottom: 8px;
  font-size: 1rem;
}
.assist__notice p {
  margin-bottom: 10px;
  color: var(--color-muted);
  font-size: 0.8rem;
  line-height: 1.65;
}
.assist__run {
  display: grid;
  gap: 16px;
}
.assist__run-head {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.assist__facts {
  display: grid;
  gap: 9px;
  margin: 0;
}
.assist__facts div {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--color-line);
  font-size: 0.76rem;
}
.assist__facts dt {
  color: var(--color-muted);
}
.assist__facts dd {
  margin: 0;
  text-align: right;
}
.assist__warning {
  padding: 10px 12px;
  border-left: 2px solid #a57427;
  background: #fbf7ed;
  font-size: 0.76rem;
  line-height: 1.6;
}
.assist__claim {
  padding-top: 14px;
  border-top: 1px solid var(--color-line);
}
.assist__claim > span,
.conversation__answer > span {
  color: var(--color-accent);
  font-size: 0.68rem;
  font-weight: 750;
  letter-spacing: 0.06em;
}
.assist__claim > p,
.conversation__answer p {
  margin: 7px 0 10px;
  font-size: 0.86rem;
  line-height: 1.7;
}
.assist__claim blockquote,
.conversation__answer blockquote {
  margin: 10px 0;
  padding: 10px 12px;
  border-left: 2px solid var(--color-line);
  background: var(--color-canvas);
  color: var(--color-muted);
  font-family: var(--font-reading);
  font-size: 0.8rem;
}
.assist__claim blockquote p {
  margin: 0 0 4px;
}
.assist__claim small {
  font-family: var(--font-ui);
  font-size: 0.67rem;
}
.conversation {
  margin-top: 10px;
  padding-top: 18px;
  border-top: 1px solid var(--color-line);
}
.conversation h2 {
  margin-bottom: 7px;
  font-size: 1rem;
}
.conversation__suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 12px 0;
}
.conversation__suggestions button {
  padding: 6px 9px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-muted);
  font-size: 0.7rem;
  text-align: left;
}
.conversation__thread {
  display: grid;
  gap: 14px;
  margin-bottom: 14px;
}
.conversation__turn {
  padding: 12px;
  background: var(--color-canvas);
}
.conversation__question {
  margin-bottom: 10px;
  font-size: 0.78rem;
  font-weight: 700;
}
.conversation__form {
  display: grid;
  gap: 10px;
}
.term-list {
  display: grid;
  gap: 12px;
}
.term-card {
  padding: 16px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
}
.term-card h2 {
  margin-bottom: 8px;
  font-size: 1rem;
}
.term-card p {
  font-size: 0.82rem;
  line-height: 1.65;
}
.term-card__example {
  padding: 10px 12px;
  background: var(--color-info);
  color: var(--color-muted);
}
.note-conflict {
  padding: 14px;
  border: 1px solid #a57427;
  background: #fbf7ed;
}
.note-conflict p {
  font-size: 0.8rem;
  white-space: pre-wrap;
}
.assist__generate {
  padding-top: 14px;
  border-top: 1px solid var(--color-line);
}
</style>
