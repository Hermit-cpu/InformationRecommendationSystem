<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";

const router = useRouter();
const auth = useAuthStore();
const current = ref("");
const next = ref("");
const confirm = ref("");
const error = ref<string | null>(null);
const submitting = ref(false);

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
  } catch {
    error.value = "密码修改失败，请检查当前密码；模拟模式不会保存真实密码。";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <section class="ui-page password-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">ACCOUNT SECURITY</p>
        <h1>设置新密码</h1>
        <p>
          临时密码只能用于登录。修改成功后当前模拟会话会退出，需要重新登录。
        </p>
      </div>
    </header>
    <form class="ui-panel ui-fields password-form" @submit.prevent="submit">
      <div class="ui-field">
        <label for="current-password">当前密码</label>
        <input
          id="current-password"
          v-model="current"
          class="ui-input"
          type="password"
          autocomplete="current-password"
        />
      </div>
      <div class="ui-field">
        <label for="new-password">新密码</label>
        <input
          id="new-password"
          v-model="next"
          class="ui-input"
          type="password"
          autocomplete="new-password"
        />
        <small>至少 8 个字符；仅保存在当前模拟服务内存中。</small>
      </div>
      <div class="ui-field">
        <label for="confirm-password">再次输入新密码</label>
        <input
          id="confirm-password"
          v-model="confirm"
          class="ui-input"
          type="password"
          autocomplete="new-password"
        />
      </div>
      <p v-if="error" class="ui-state ui-state--error" role="alert">
        {{ error }}
      </p>
      <div class="ui-actions">
        <button
          class="ui-button ui-button--primary"
          type="submit"
          :disabled="submitting"
        >
          {{ submitting ? "正在保存…" : "保存并重新登录" }}
        </button>
        <button
          class="ui-button"
          type="button"
          @click="auth.logout().then(() => router.replace({ name: 'login' }))"
        >
          退出
        </button>
      </div>
    </form>
  </section>
</template>

<style scoped>
.password-page {
  max-width: 760px;
  margin-inline: auto;
}
.password-form {
  max-width: 560px;
}
</style>
