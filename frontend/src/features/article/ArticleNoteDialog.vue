<script setup lang="ts">
import { computed, ref, watch } from "vue";
import AppDialog from "../../components/AppDialog.vue";
import type { ArticleDetail } from "../../contracts/article";
import type { Note } from "../../contracts/library";
import { services } from "../../services";
import { ReaderServiceError } from "../../services/types";
import { useUnsavedGuard } from "../common/use-unsaved-guard";

const props = defineProps<{
  article: ArticleDetail;
  open: boolean;
}>();
const emit = defineEmits<{ "update:open": [open: boolean] }>();

const note = ref<Note | null>(null);
const body = ref("");
const savedBody = ref("");
const serverBody = ref<string | null>(null);
const etag = ref<string | null>(null);
const loading = ref(false);
const saving = ref(false);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const deleteOpen = ref(false);
const closeConfirmOpen = ref(false);
let loadedArticleId = "";

const dirty = computed(() => body.value !== savedBody.value);
const {
  dialogOpen: leaveDialogOpen,
  confirmLeave,
  cancelLeave,
} = useUnsavedGuard(() => dirty.value && props.open);

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  serverBody.value = null;
  try {
    const current = await services.library.getNote(props.article.article_id);
    note.value = current;
    etag.value = current?.etag ?? null;
    body.value = current?.body ?? "";
    savedBody.value = body.value;
    loadedArticleId = props.article.article_id;
  } catch (cause) {
    error.value = messageOf(cause, "笔记暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

function requestClose() {
  if (dirty.value) {
    closeConfirmOpen.value = true;
    return;
  }
  emit("update:open", false);
}

async function save() {
  saving.value = true;
  error.value = null;
  notice.value = null;
  try {
    const saved = await services.library.saveNote(
      props.article.article_id,
      body.value,
      etag.value,
    );
    note.value = saved;
    etag.value = saved.etag;
    savedBody.value = body.value;
    serverBody.value = null;
    notice.value = "笔记已保存。";
  } catch (cause) {
    if (cause instanceof ReaderServiceError && cause.status === 412) {
      const latest = await services.library.getNote(props.article.article_id);
      serverBody.value = latest?.body ?? "";
      error.value =
        "笔记版本冲突：另一标签页已保存新版本。你的草稿仍保留，可先比较再决定。";
    } else {
      error.value = messageOf(cause, "笔记保存失败，草稿仍保留。");
    }
  } finally {
    saving.value = false;
  }
}

function adoptServerVersion() {
  body.value = serverBody.value ?? "";
  savedBody.value = body.value;
  void services.library.getNote(props.article.article_id).then((latest) => {
    note.value = latest;
    etag.value = latest?.etag ?? null;
    serverBody.value = null;
    error.value = null;
  });
}

async function removeNote() {
  if (!etag.value) return;
  try {
    const deleted = await services.library.deleteNote(
      props.article.article_id,
      etag.value,
    );
    note.value = deleted;
    etag.value = deleted.etag;
    body.value = "";
    savedBody.value = "";
    deleteOpen.value = false;
    notice.value = "笔记已删除，收藏、已读和历史保持不变。";
  } catch (cause) {
    deleteOpen.value = false;
    error.value = messageOf(cause, "笔记删除失败。");
  }
}

function discardAndClose() {
  closeConfirmOpen.value = false;
  body.value = savedBody.value;
  emit("update:open", false);
}

watch(
  () => props.article.article_id,
  () => {
    loadedArticleId = "";
    if (props.open) void load();
  },
);

watch(
  () => props.open,
  (open) => {
    if (!open) {
      body.value = savedBody.value;
      error.value = null;
      notice.value = null;
      serverBody.value = null;
      return;
    }
    if (loadedArticleId !== props.article.article_id) void load();
  },
  { immediate: true },
);
</script>

<template>
  <AppDialog :open="open" title="我的笔记" @close="requestClose">
    <p class="note-dialog__article">{{ article.title }}</p>
    <p v-if="loading" class="ui-state" role="status">正在加载笔记…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <template v-if="!loading">
      <p v-if="note?.status === 'deleted'" class="ui-state">
        这篇笔记已删除。写下新内容并保存，即可由你主动重建。
      </p>
      <label class="note-dialog__field">
        <span>我的理解与疑问</span>
        <textarea
          v-model="body"
          rows="11"
          maxlength="20000"
          placeholder="写下自己的理解、疑问或判断变化…"
        />
      </label>
      <div class="note-dialog__foot">
        <span>{{ body.length }} / 20000</span>
        <span v-if="dirty">有未保存修改</span>
        <span v-else>已与服务版本一致</span>
      </div>

      <div v-if="serverBody !== null" class="note-dialog__conflict">
        <p class="ui-eyebrow">SERVER VERSION</p>
        <p>{{ serverBody || "服务器版本为空。" }}</p>
        <button class="ui-button" type="button" @click="adoptServerVersion">
          用服务器版本替换草稿
        </button>
      </div>

      <div class="ui-actions note-dialog__actions">
        <button
          class="ui-button ui-button--primary"
          type="button"
          :disabled="saving || !body.trim() || !dirty"
          @click="save"
        >
          {{ saving ? "正在保存…" : "保存笔记" }}
        </button>
        <button
          v-if="note?.status === 'active'"
          class="ui-link-button"
          type="button"
          @click="deleteOpen = true"
        >
          删除笔记
        </button>
        <button class="ui-link-button" type="button" @click="requestClose">
          关闭
        </button>
      </div>
    </template>

    <AppDialog :open="deleteOpen" title="删除笔记" @close="deleteOpen = false">
      <p>删除后正文清空，收藏、已读与历史保留。</p>
      <div class="ui-actions">
        <button class="ui-button" type="button" @click="deleteOpen = false">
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
      :open="closeConfirmOpen"
      title="笔记尚未保存"
      @close="closeConfirmOpen = false"
    >
      <p>关闭后当前修改会丢弃，不会写入浏览器存储。</p>
      <div class="ui-actions">
        <button
          class="ui-button"
          type="button"
          @click="closeConfirmOpen = false"
        >
          继续编辑
        </button>
        <button
          class="ui-button ui-button--danger"
          type="button"
          @click="discardAndClose"
        >
          放弃修改并关闭
        </button>
      </div>
    </AppDialog>

    <AppDialog
      :open="leaveDialogOpen"
      title="笔记尚未保存"
      @close="cancelLeave"
    >
      <p>当前笔记有未保存修改，离开后不会自动保存。</p>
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
  </AppDialog>
</template>

<style scoped>
.note-dialog__article {
  margin: -6px 0 18px;
  color: var(--color-muted);
  font-size: 0.8rem;
  line-height: 1.55;
}
.note-dialog__field {
  display: grid;
  gap: 7px;
}
.note-dialog__field > span {
  font-size: 0.78rem;
  font-weight: 700;
}
.note-dialog__field textarea {
  width: 100%;
  min-height: 220px;
  padding: 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  color: var(--color-ink);
  font-family: var(--font-reading);
  font-size: 0.96rem;
  line-height: 1.7;
  resize: vertical;
}
.note-dialog__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 7px;
  color: var(--color-muted);
  font-size: 0.68rem;
}
.note-dialog__conflict {
  margin-top: 16px;
  padding: 13px;
  border: 1px solid #a57427;
  background: #fbf7ed;
}
.note-dialog__conflict p {
  font-size: 0.8rem;
  white-space: pre-wrap;
}
.note-dialog__actions {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--color-line);
}
</style>
