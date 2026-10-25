<script setup lang="ts">
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useReaderStore } from "../stores/reader";
import { isMockData } from "../services/data-mode";

const router = useRouter();
const auth = useAuthStore();
const reader = useReaderStore();

const navGroups = [
  {
    label: "运行与内容",
    links: [
      { to: "/admin", label: "总览", exact: true },
      { to: "/admin/sources", label: "来源与采集" },
      { to: "/admin/articles", label: "资讯管理" },
      { to: "/admin/data-quality", label: "数据质量" },
    ],
  },
  {
    label: "策略与实验",
    links: [
      { to: "/admin/recommendation", label: "推荐策略" },
      { to: "/admin/world", label: "要闻编排" },
      { to: "/admin/datasets", label: "实验数据集" },
      { to: "/admin/experiments", label: "实验运行" },
      { to: "/admin/experiment-results", label: "实验结果" },
    ],
  },
  {
    label: "系统",
    links: [
      { to: "/admin/jobs", label: "任务与清理" },
      { to: "/admin/accounts", label: "账号管理" },
      { to: "/admin/translation", label: "翻译设置" },
    ],
  },
];

async function signOut() {
  await auth.logout();
  reader.reset();
  await router.replace({ name: "login" });
}
</script>

<template>
  <div class="admin-shell">
    <a class="reader-skip-link" href="#admin-main">跳到管理正文</a>
    <header class="admin-topbar">
      <RouterLink class="admin-brand" to="/admin"
        >THE READER <span>ADMIN</span></RouterLink
      >
      <div class="admin-topbar__meta">
        <span class="simulation-label">{{
          isMockData ? "模拟环境 · 非真实数据" : "管理端 · 真实数据"
        }}</span>
        <span class="admin-topbar__identity">{{
          auth.user?.display_name
        }}</span>
        <RouterLink class="admin-topbar__link" to="/">返回阅读端</RouterLink>
        <button class="admin-topbar__link" type="button" @click="signOut">
          退出登录
        </button>
      </div>
    </header>
    <div class="admin-body">
      <aside class="admin-nav" aria-label="管理导航">
        <p class="admin-nav__warning">
          {{
            isMockData
              ? "管理端为模拟交互。权限、采集、指标与清理结果都未连接真实服务。"
              : "账号、采集、文章与任务由服务端检查；实验与 AI 仍为未接入状态。"
          }}
        </p>
        <nav>
          <section v-for="group in navGroups" :key="group.label">
            <h2>{{ group.label }}</h2>
            <RouterLink
              v-for="link in group.links"
              :key="link.to"
              :to="link.to"
              :class="{
                'is-active': link.exact
                  ? $route.path === link.to
                  : $route.path.startsWith(link.to),
              }"
            >
              {{ link.label }}
            </RouterLink>
          </section>
        </nav>
        <RouterLink class="admin-nav__reader" to="/">← 阅读端首页</RouterLink>
      </aside>
      <main id="admin-main" class="admin-main">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.admin-shell {
  min-height: 100vh;
  background: var(--color-canvas);
}
.admin-topbar {
  position: sticky;
  z-index: 10;
  top: 0;
  display: flex;
  min-height: 64px;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 10px clamp(18px, 3vw, 34px);
  border-bottom: 1px solid var(--color-line);
  background: var(--color-ink);
  color: var(--color-surface);
}
.admin-brand {
  white-space: nowrap;
  color: var(--color-surface);
  font-size: 1.05rem;
  font-weight: 850;
  letter-spacing: -0.02em;
  text-decoration: none;
}
.admin-brand span {
  color: #8ed3d8;
}
.admin-topbar__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 18px;
  font-size: 0.75rem;
  line-height: 1;
}
.admin-topbar__identity {
  display: inline-flex;
  align-items: center;
  height: 28px;
  color: var(--color-surface);
  white-space: nowrap;
}
.admin-topbar__link {
  display: inline-flex;
  height: 28px;
  min-height: 0;
  align-items: center;
  padding: 0 2px;
  border: 0;
  background: transparent;
  color: #c3d0d7;
  font-size: 0.75rem;
  line-height: 1;
  text-decoration: none;
  white-space: nowrap;
}
.admin-topbar__link:hover {
  color: var(--color-surface);
}
.admin-topbar .simulation-label {
  height: 28px;
  min-height: 28px;
  padding-inline: 9px;
  align-items: center;
  border-color: #405563;
  background: #223c4c;
  color: var(--color-surface);
  line-height: 1;
}
.admin-body {
  display: grid;
  min-width: 0;
  grid-template-columns: 230px minmax(0, 1fr);
  min-height: calc(100vh - 64px);
}
.admin-nav {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  padding: 24px 18px;
  border-right: 1px solid var(--color-line);
  background: var(--color-surface);
}
.admin-nav__warning {
  margin-bottom: 24px;
  padding: 12px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-muted);
  font-size: 0.7rem;
  line-height: 1.55;
}
.admin-nav section + section {
  margin-top: 24px;
}
.admin-nav h2 {
  margin-bottom: 8px;
  color: var(--color-muted);
  font-size: 0.64rem;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.admin-nav a {
  display: flex;
  min-height: 38px;
  align-items: center;
  padding: 7px 10px;
  border-radius: var(--radius-sm);
  color: var(--color-ink);
  font-size: 0.82rem;
  text-decoration: none;
}
.admin-nav a:hover,
.admin-nav a.router-link-exact-active.is-active {
  background: var(--color-info);
  color: var(--color-accent);
}
.admin-nav a.is-active {
  color: var(--color-accent);
  font-weight: 700;
}
.admin-nav__reader {
  margin-top: 28px;
  border-top: 1px solid var(--color-line);
  padding-top: 16px !important;
}
.admin-main {
  min-width: 0;
  padding: 0 clamp(20px, 3.5vw, 46px) 70px;
}
@media (max-width: 600px) {
  .admin-topbar {
    align-items: flex-start;
    flex-direction: column;
    gap: 10px;
    padding-block: 14px;
  }
  .admin-topbar__meta {
    width: 100%;
  }
}
@media (max-width: 900px) {
  .admin-body {
    grid-template-columns: 1fr;
  }
  .admin-nav {
    border-right: 0;
    border-bottom: 1px solid var(--color-line);
  }
  .admin-nav__warning,
  .admin-nav > nav > section h2 {
    display: none;
  }
  .admin-nav > nav {
    min-width: 0;
    max-width: 100%;
    display: flex;
    gap: 6px;
    overflow-x: auto;
    overscroll-behavior-inline: contain;
  }
  .admin-nav section {
    display: flex;
    gap: 4px;
    margin: 0 !important;
  }
  .admin-nav a {
    flex-shrink: 0;
    white-space: nowrap;
  }
  .admin-nav__reader {
    display: none !important;
  }
}
</style>
