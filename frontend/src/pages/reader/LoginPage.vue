<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const username = ref("");
const password = ref("");
const error = ref<string | null>(null);
const submitting = ref(false);
const notice = computed(() => {
  if (typeof route.query.changed === "string")
    return "密码已更新，请重新登录。";
  if (route.query.expired === "1") {
    return "会话已失效。重新登录后会返回原站内页面，登录地址不会被记录为返回目标。";
  }
  return null;
});

const demoAccounts = [
  {
    username: "reader-a",
    password: "reader-demo",
    label: "读者 A · 已有整理数据",
  },
  { username: "reader-b", password: "reader-demo", label: "读者 B · 初次改密" },
  { username: "admin", password: "admin-demo", label: "管理员 · 阅读与管理" },
];

function safeReturnTo(): string {
  const value =
    typeof route.query.returnTo === "string" ? route.query.returnTo : "/";
  return value.startsWith("/") &&
    !value.startsWith("//") &&
    !value.startsWith("/login") &&
    !value.startsWith("/settings/password")
    ? value
    : "/";
}

function useDemo(account: (typeof demoAccounts)[number]) {
  username.value = account.username;
  password.value = account.password;
}

async function submit() {
  error.value = null;
  if (!username.value.trim() || !password.value) {
    error.value = "请输入模拟账号和密码。";
    return;
  }
  submitting.value = true;
  try {
    const session = await auth.login(username.value, password.value);
    if (session.must_change_password) {
      await router.replace({ name: "password" });
      return;
    }
    const returnTo = safeReturnTo();
    await router.replace(
      returnTo === "/" && session.user?.roles.includes("admin")
        ? { name: "admin-overview" }
        : returnTo,
    );
  } catch {
    error.value = "模拟账号或密码不正确。";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="login-page">
    <section class="login-brand" aria-label="产品说明">
      <p class="login-brand__label">THE READER · 模拟演示</p>
      <p class="login-brand__name">THE<br />READER</p>
      <p class="login-brand__statement">
        先把阅读做好，再让整理与解读安静地进入同一工作区。
      </p>
      <p class="login-brand__note">
        本页不连接真实账号系统。所有账号、资讯、推荐理由、统计与 AI
        内容均为固定虚构数据。
      </p>
    </section>

    <main class="login-panel">
      <div class="login-panel__inner">
        <p class="ui-eyebrow">READER ACCESS</p>
        <h1>登录阅读端</h1>
        <p class="login-panel__intro">
          登录后可查看个人收藏、笔记、历史、兴趣、模型配置与管理入口。
        </p>

        <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>
        <form class="ui-fields" @submit.prevent="submit">
          <div class="ui-field">
            <label for="login-username">账号</label>
            <input
              id="login-username"
              v-model="username"
              class="ui-input"
              name="username"
              autocomplete="username"
            />
          </div>
          <div class="ui-field">
            <label for="login-password">密码</label>
            <input
              id="login-password"
              v-model="password"
              class="ui-input"
              name="password"
              type="password"
              autocomplete="current-password"
            />
          </div>
          <p v-if="error" class="ui-state ui-state--error" role="alert">
            {{ error }}
          </p>
          <button
            class="ui-button ui-button--primary"
            type="submit"
            :disabled="submitting"
          >
            {{ submitting ? "正在登录…" : "登录" }}
          </button>
        </form>

        <section class="login-demo" aria-labelledby="demo-title">
          <h2 id="demo-title">固定模拟身份</h2>
          <p>点击填入模拟凭据；不会创建真实会话。</p>
          <div class="login-demo__list">
            <button
              v-for="account in demoAccounts"
              :key="account.username"
              type="button"
              class="login-demo__account"
              @click="useDemo(account)"
            >
              <strong>{{ account.label }}</strong>
              <span>{{ account.username }} / {{ account.password }}</span>
            </button>
          </div>
        </section>
      </div>
    </main>
  </div>
</template>

<style scoped>
.login-page {
  display: grid;
  min-height: 100vh;
  grid-template-columns: minmax(0, 1.05fr) minmax(420px, 0.95fr);
  background: var(--color-surface);
}
.login-brand {
  display: flex;
  min-height: 100vh;
  flex-direction: column;
  justify-content: space-between;
  padding: clamp(34px, 6vw, 76px);
  background: var(--color-ink);
  color: var(--color-surface);
}
.login-brand__label {
  color: #8ed3d8;
  font-size: 0.72rem;
  font-weight: 750;
  letter-spacing: 0.16em;
}
.login-brand__name {
  margin-block: auto;
  font-size: clamp(3.6rem, 9vw, 8rem);
  font-weight: 850;
  letter-spacing: -0.075em;
  line-height: 0.86;
}
.login-brand__statement {
  max-width: 560px;
  font-size: clamp(1.05rem, 1.5vw, 1.35rem);
  line-height: 1.65;
}
.login-brand__note {
  max-width: 520px;
  color: #a9bdc9;
  font-size: 0.78rem;
  line-height: 1.7;
}
.login-panel {
  display: grid;
  place-items: center;
  padding: clamp(28px, 5vw, 64px);
  background: var(--color-canvas);
}
.login-panel__inner {
  width: min(100%, 500px);
}
.login-panel h1 {
  margin-bottom: 12px;
  font-size: clamp(2rem, 4vw, 3rem);
  letter-spacing: -0.04em;
}
.login-panel__intro {
  margin-bottom: 30px;
  color: var(--color-muted);
  line-height: 1.7;
}
.login-demo {
  margin-top: 34px;
  padding-top: 24px;
  border-top: 1px solid var(--color-line);
}
.login-demo h2 {
  margin-bottom: 6px;
  font-size: 1rem;
}
.login-demo > p {
  color: var(--color-muted);
  font-size: 0.78rem;
}
.login-demo__list {
  display: grid;
  gap: 8px;
  margin-top: 16px;
}
.login-demo__account {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 16px;
  min-height: 48px;
  padding: 10px 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  text-align: left;
}
.login-demo__account:hover {
  border-color: var(--color-accent);
}
.login-demo__account strong {
  font-size: 0.82rem;
}
.login-demo__account span {
  color: var(--color-muted);
  font-size: 0.72rem;
}
@media (max-width: 860px) {
  .login-page {
    grid-template-columns: 1fr;
  }
  .login-brand {
    min-height: auto;
    gap: 32px;
  }
  .login-brand__name {
    margin-block: 20px;
    font-size: clamp(3rem, 16vw, 5rem);
  }
  .login-brand__note {
    display: none;
  }
}
</style>
