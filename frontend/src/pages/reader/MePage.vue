<script setup lang="ts">
import { useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { useReaderStore } from "../../stores/reader";
import { isMockData } from "../../services/data-mode";

const router = useRouter();
const auth = useAuthStore();
const reader = useReaderStore();

async function signOut() {
  await auth.logout();
  reader.reset();
  await router.replace({ name: "login" });
}

const entries = [
  {
    to: "/me/history",
    title: "阅读历史",
    description: "找回读过的文章，保留历史并标为未读。",
  },
  {
    to: "/favorites",
    title: "收藏与分组",
    description: "一篇收藏可同时属于多个分组。",
  },
  {
    to: "/notes",
    title: "个人笔记",
    description: "每位用户每篇文章保留一份可持续编辑的笔记。",
  },
  {
    to: "/settings/interests",
    title: "兴趣设置",
    description: "主题与英文关键词，修改只在下一轮刷新采用。",
  },
  {
    to: "/settings/feedback",
    title: "不感兴趣",
    description: "查看并撤销负反馈，不改变已读状态。",
  },
  {
    to: "/settings/model",
    title: "个人模型服务",
    description: "管理只属于自己的模型协议、地址与密钥状态。",
  },
];
</script>

<template>
  <section class="ui-page me-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">MY READING DESK</p>
        <h1>{{ auth.user?.display_name ?? "我的阅读" }}</h1>
        <p>
          当前账号：{{ auth.user?.username }}。{{
            isMockData
              ? "界面以模拟身份显示数据隔离，不代表真实登录或服务端权限。"
              : "账号、权限与个人数据由服务端校验并按账号隔离。"
          }}
        </p>
      </div>
      <div class="ui-actions">
        <RouterLink
          v-if="auth.isAdmin"
          class="ui-button ui-button--primary"
          to="/admin"
          >进入管理后台</RouterLink
        >
        <button class="ui-button" type="button" @click="signOut">
          退出登录
        </button>
      </div>
    </header>

    <div class="me-identity">
      <div>
        <p class="ui-eyebrow">CURRENT IDENTITY</p>
        <p class="me-identity__name">{{ auth.user?.display_name }}</p>
      </div>
      <dl>
        <div>
          <dt>角色</dt>
          <dd>{{ auth.user?.roles.join(" · ") }}</dd>
        </div>
        <div>
          <dt>数据模式</dt>
          <dd>{{ isMockData ? "固定模拟数据" : "数据库持久数据" }}</dd>
        </div>
        <div>
          <dt>会话保存</dt>
          <dd>{{ isMockData ? "仅当前页面内存" : "服务端会话" }}</dd>
        </div>
      </dl>
      <p class="ui-note">
        {{
          isMockData
            ? "切换账号请退出后使用登录页显示的另一个固定模拟身份。上一账号的个人状态会从当前页面内存中清除。"
            : "切换账号请退出后重新登录；个人数据保存在服务端，不会带到其他账号。"
        }}
      </p>
    </div>

    <div class="me-grid">
      <RouterLink
        v-for="entry in entries"
        :key="entry.to"
        class="me-entry"
        :to="entry.to"
      >
        <span aria-hidden="true">→</span>
        <h2>{{ entry.title }}</h2>
        <p>{{ entry.description }}</p>
      </RouterLink>
    </div>

    <section class="ui-panel me-security">
      <div>
        <h2>账号与安全</h2>
        <p>
          修改密码会撤销当前会话。{{
            isMockData
              ? "模拟模式不接受或持久保存真实凭据。"
              : "请使用至少 8 个字符的新密码。"
          }}
        </p>
      </div>
      <button
        class="ui-button"
        type="button"
        @click="auth.openPasswordDialog()"
      >
        修改密码
      </button>
    </section>
  </section>
</template>

<style scoped>
.me-page {
  max-width: var(--reader-frame-max);
  margin-inline: auto;
}
.me-identity {
  display: grid;
  grid-template-columns: minmax(180px, 0.8fr) minmax(300px, 1.4fr) minmax(
      220px,
      0.9fr
    );
  gap: clamp(20px, 4vw, 48px);
  margin-bottom: 34px;
  padding: 26px 28px;
  background: var(--color-ink);
  color: var(--color-surface);
}
.me-identity__name {
  margin: 0;
  font-size: clamp(1.6rem, 3vw, 2.4rem);
  font-weight: 800;
  letter-spacing: -0.04em;
}
.me-identity dl {
  display: grid;
  gap: 13px;
  margin: 0;
}
.me-identity dl div {
  display: grid;
  grid-template-columns: 80px 1fr;
  gap: 12px;
}
.me-identity dt {
  color: #a9bdc9;
  font-size: 0.72rem;
}
.me-identity dd {
  margin: 0;
  font-size: 0.84rem;
}
.me-identity .ui-note {
  margin: 0;
  color: #c3d0d7;
}
.me-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border-top: 1px solid var(--color-line);
  border-left: 1px solid var(--color-line);
}
.me-entry {
  min-height: 190px;
  padding: 24px;
  border-right: 1px solid var(--color-line);
  border-bottom: 1px solid var(--color-line);
  color: var(--color-ink);
  text-decoration: none;
}
.me-entry > span {
  color: var(--color-accent);
  font-size: 1.2rem;
}
.me-entry h2 {
  margin: 30px 0 10px;
  font-size: 1.2rem;
}
.me-entry p {
  margin: 0;
  color: var(--color-muted);
  font-size: 0.83rem;
  line-height: 1.65;
}
.me-entry:hover {
  background: var(--color-info);
}
.me-security {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-top: 34px;
}
.me-security h2 {
  margin-bottom: 6px;
  font-size: 1rem;
}
.me-security p {
  margin: 0;
  color: var(--color-muted);
  font-size: 0.82rem;
}
@media (max-width: 900px) {
  .me-identity {
    grid-template-columns: 1fr 1fr;
  }
  .me-identity .ui-note {
    grid-column: 1 / -1;
  }
  .me-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 560px) {
  .me-identity,
  .me-grid {
    grid-template-columns: 1fr;
  }
}
</style>
