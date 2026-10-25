<script setup lang="ts">
import { ref, watch } from "vue";
import { useRouter } from "vue-router";
import { ShieldCheck } from "@lucide/vue";
import { useAuthStore } from "../stores/auth";
import { ReaderServiceError } from "../services/types";
import { isMockData } from "../services/data-mode";
import AppDialog from "./AppDialog.vue";

const props = defineProps<{ open: boolean; forced: boolean }>();
const emit = defineEmits<{
  close: [];
  signout: [];
}>();

const router = useRouter();
const auth = useAuthStore();
const current = ref("");
const next = ref("");
const confirm = ref("");
const error = ref<string | null>(null);
const submitting = ref(false);

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    current.value = "";
    next.value = "";
    confirm.value = "";
    error.value = null;
  },
);

async function submit() {
  error.value = null;
  if (next.value.length < 8) {
    error.value = "新密码至少需要 8 个字符。";
    return;
  }
  if (next.value !== confirm.value) {
    error.value = "两次输入的新密码不一致。";
    return;
  }
  submitting.value = true;
  try {
    await auth.changePassword(current.value, next.value);
    await router.replace({ name: "login", query: { changed: "1" } });
  } catch (cause) {
    error.value =
      cause instanceof ReaderServiceError
        ? cause.detail
        : "密码修改失败，请检查当前密码。";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <AppDialog
    :open="open"
    :title="forced ? '设置新密码' : '修改密码'"
    :dismissible="!forced"
    @close="emit('close')"
  >
    <div class="password-dialog__intro">
      <ShieldCheck :size="18" aria-hidden="true" />
      <p v-if="forced">
        当前账号使用临时密码。为保护会话，请先设置新密码；完成后需要重新登录。
      </p>
      <p v-else>
        修改后会撤销当前会话，需要重新登录。{{
          isMockData
            ? "模拟模式不会保存真实密码。"
            : "新密码会由服务端安全散列保存。"
        }}
      </p>
    </div>

    <form class="ui-fields" @submit.prevent="submit">
      <div class="ui-field">
        <label for="change-current-password">当前密码</label>
        <input
          id="change-current-password"
          v-model="current"
          class="ui-input"
          type="password"
          autocomplete="current-password"
          autofocus
        />
      </div>
      <div class="ui-field">
        <label for="change-new-password">新密码</label>
        <input
          id="change-new-password"
          v-model="next"
          class="ui-input"
          type="password"
          autocomplete="new-password"
        />
        <small>{{
          isMockData
            ? "至少 8 个字符；只保存在当前模拟服务内存中。"
            : "至少 8 个字符。"
        }}</small>
      </div>
      <div class="ui-field">
        <label for="change-confirm-password">再次输入新密码</label>
        <input
          id="change-confirm-password"
          v-model="confirm"
          class="ui-input"
          type="password"
          autocomplete="new-password"
        />
      </div>
      <p v-if="error" class="ui-state ui-state--error" role="alert">
        {{ error }}
      </p>
      <div class="password-dialog__actions">
        <button
          v-if="forced"
          class="ui-link-button"
          type="button"
          @click="emit('signout')"
        >
          退出登录
        </button>
        <button
          v-else
          class="ui-link-button"
          type="button"
          @click="emit('close')"
        >
          取消
        </button>
        <button
          class="ui-button ui-button--primary"
          type="submit"
          :disabled="submitting"
        >
          {{ submitting ? "正在更新…" : "保存并重新登录" }}
        </button>
      </div>
    </form>
  </AppDialog>
</template>

<style scoped>
.password-dialog__intro {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 20px;
  padding: 12px 14px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-muted);
  font-size: 0.8rem;
  line-height: 1.6;
}
.password-dialog__intro svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--color-accent);
}
.password-dialog__intro p {
  margin: 0;
}
.password-dialog__actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 4px;
}
</style>
