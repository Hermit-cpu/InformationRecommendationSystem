<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import AppDialog from "../../components/AppDialog.vue";
import type { AdminAccount } from "../../contracts/admin";
import type { Role } from "../../contracts/account";
import { services } from "../../services";
import { isMockData } from "../../services/data-mode";
import { ReaderServiceError } from "../../services/types";

const accounts = ref<AdminAccount[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);
const notice = ref<string | null>(null);
const form = reactive({
  username: "",
  display_name: "",
  role: "reader" as "reader" | "admin",
  initial_password: "",
});

function messageOf(cause: unknown, fallback: string): string {
  return cause instanceof ReaderServiceError ? cause.detail : fallback;
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    accounts.value = await services.admin.accounts();
  } catch (cause) {
    error.value = messageOf(cause, "账号列表暂时无法加载。");
  } finally {
    loading.value = false;
  }
}

async function create() {
  error.value = null;
  notice.value = null;
  try {
    const created = await services.admin.createAccount({ ...form });
    accounts.value.push(created);
    form.username = "";
    form.display_name = "";
    form.initial_password = "";
    notice.value = isMockData
      ? "模拟账号已创建，并要求首次登录修改临时密码。密码不会回显或写入日志。"
      : "账号已创建，首次登录需要修改临时密码。密码不会回显或写入日志。";
  } catch (cause) {
    error.value = messageOf(cause, "账号创建失败。");
  }
}

async function toggleStatus(account: AdminAccount) {
  error.value = null;
  try {
    const updated = await services.admin.updateAccount(
      account.id,
      { status: account.status === "active" ? "disabled" : "active" },
      account.etag,
    );
    Object.assign(account, updated);
    notice.value = `账号 ${account.username} 已${account.status === "active" ? "启用" : "停用"}。`;
  } catch (cause) {
    error.value = messageOf(cause, "账号状态变更失败。");
  }
}

async function changeRole(account: AdminAccount, value: string) {
  error.value = null;
  notice.value = null;
  const roles: Role[] = value === "admin" ? ["reader", "admin"] : ["reader"];
  try {
    Object.assign(
      account,
      await services.admin.updateAccount(account.id, { roles }, account.etag),
    );
    notice.value = `账号 ${account.username} 的角色已更新。`;
  } catch (cause) {
    error.value = messageOf(cause, "角色修改失败。");
  }
}

const resetTarget = ref<AdminAccount | null>(null);
const resetPasswordValue = ref("");
const resetOpen = ref(false);

function openReset(account: AdminAccount) {
  resetTarget.value = account;
  resetPasswordValue.value = "";
  resetOpen.value = true;
}

async function submitReset() {
  if (!resetTarget.value) return;
  error.value = null;
  try {
    const result = await services.admin.resetPassword(
      resetTarget.value.id,
      resetPasswordValue.value,
    );
    resetOpen.value = false;
    await load();
    notice.value = result.message;
  } catch (cause) {
    error.value = messageOf(cause, "密码重置失败。");
  }
}

onMounted(load);
</script>

<template>
  <section class="ui-page">
    <header class="ui-page-header">
      <div class="ui-page-header__copy">
        <p class="ui-eyebrow">
          {{ isMockData ? "ACCOUNTS · SIMULATED" : "ACCOUNTS" }}
        </p>
        <h1>账号管理</h1>
        <p>
          创建账号、角色、启停与临时密码重置。管理员同时是阅读用户，但不获得读取他人笔记或模型密钥的入口。
        </p>
      </div>
      <button class="ui-button" type="button" @click="load">重新读取</button>
    </header>

    <p v-if="loading" class="ui-state" role="status">正在读取账号…</p>
    <p v-if="error" class="ui-state ui-state--error" role="alert">
      {{ error }}
    </p>
    <p v-if="notice" class="ui-state" role="status">{{ notice }}</p>

    <form class="ui-panel account-form" @submit.prevent="create">
      <h2>创建账号</h2>
      <div class="ui-fields account-form__fields">
        <div class="ui-field">
          <label for="account-username">用户名</label
          ><input
            id="account-username"
            v-model="form.username"
            class="ui-input"
            autocomplete="off"
            placeholder="lowercase-name"
          />
        </div>
        <div class="ui-field">
          <label for="account-display">显示名称</label
          ><input
            id="account-display"
            v-model="form.display_name"
            class="ui-input"
          />
        </div>
        <div class="ui-field">
          <label for="account-role">角色</label>
          <select id="account-role" v-model="form.role" class="ui-select">
            <option value="reader">阅读用户</option>
            <option value="admin">管理员</option>
          </select>
        </div>
        <div class="ui-field">
          <label for="account-password">临时密码</label
          ><input
            id="account-password"
            v-model="form.initial_password"
            class="ui-input"
            type="password"
            autocomplete="new-password"
          /><small>{{
            isMockData
              ? "至少 8 个字符；只在本次模拟请求中使用。"
              : "至少 8 个字符；请通过安全渠道转交。"
          }}</small>
        </div>
      </div>
      <button
        class="ui-button ui-button--primary"
        type="submit"
        :disabled="!form.username || !form.initial_password"
      >
        创建账号
      </button>
    </form>

    <div class="ui-table-wrap account-table">
      <table class="ui-table">
        <thead>
          <tr>
            <th>账号</th>
            <th>角色</th>
            <th>状态</th>
            <th>首次改密</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="account in accounts" :key="account.id">
            <td>
              <strong>{{ account.display_name }}</strong
              ><br /><small>{{ account.username }}</small>
            </td>
            <td>
              <select
                class="ui-select account-role"
                :value="account.roles.includes('admin') ? 'admin' : 'reader'"
                :aria-label="`修改 ${account.username} 的角色`"
                @change="
                  changeRole(
                    account,
                    ($event.target as HTMLSelectElement).value,
                  )
                "
              >
                <option value="reader">阅读用户</option>
                <option value="admin">管理员</option>
              </select>
            </td>
            <td>
              <span
                class="ui-badge"
                :class="{ 'ui-badge--muted': account.status !== 'active' }"
                >{{ account.status }}</span
              >
            </td>
            <td>{{ account.must_change_password ? "需要" : "不需要" }}</td>
            <td>
              <div class="ui-actions">
                <button
                  class="ui-link-button"
                  type="button"
                  @click="toggleStatus(account)"
                >
                  {{ account.status === "active" ? "停用" : "启用" }}
                </button>
                <button
                  class="ui-link-button"
                  type="button"
                  @click="openReset(account)"
                >
                  重置密码
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <p class="ui-note account-boundary">
      管理员不能读取其他用户的私人笔记、模型密钥或 AI
      对话；本页不提供公开注册入口。
    </p>

    <AppDialog :open="resetOpen" title="重置密码" @close="resetOpen = false">
      <form class="ui-fields" @submit.prevent="submitReset">
        <p class="ui-note">
          为
          {{ resetTarget?.username }}
          设置新的临时密码。保存后该账号全部会话失效，
          用户首次登录需再次修改密码；临时密码不会在响应或日志中回显。
        </p>
        <div class="ui-field">
          <label for="reset-password">新临时密码</label>
          <input
            id="reset-password"
            v-model="resetPasswordValue"
            class="ui-input"
            type="password"
            autocomplete="new-password"
            minlength="8"
          />
        </div>
        <button
          class="ui-button ui-button--primary"
          type="submit"
          :disabled="resetPasswordValue.length < 8"
        >
          保存并撤销会话
        </button>
      </form>
    </AppDialog>
  </section>
</template>

<style scoped>
.account-form h2 {
  margin-bottom: 18px;
  font-size: 1.1rem;
}
.account-form__fields {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.account-form .ui-button {
  margin-top: 18px;
}
.account-table {
  margin-top: 24px;
}
.account-role {
  min-width: 108px;
  min-height: 36px;
  padding: 6px 8px;
}
small {
  color: var(--color-muted);
  font-size: 0.7rem;
}
.account-boundary {
  margin-top: 20px;
}
@media (max-width: 900px) {
  .account-form__fields {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 560px) {
  .account-form__fields {
    grid-template-columns: 1fr;
  }
}
</style>
