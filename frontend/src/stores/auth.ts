import { computed, ref } from "vue";
import { defineStore } from "pinia";
import type { Session, UserAccount } from "../contracts/account";
import { services } from "../services";

export const useAuthStore = defineStore("auth", () => {
  const session = ref<Session | null>(null);
  const loading = ref(false);
  let initialised = false;

  const user = computed<UserAccount | null>(() => session.value?.user ?? null);
  const authenticated = computed(() => Boolean(session.value?.authenticated));
  const mustChangePassword = computed(
    () => session.value?.must_change_password ?? false,
  );
  const isAdmin = computed(() => user.value?.roles.includes("admin") ?? false);

  async function initialize(): Promise<void> {
    if (initialised || loading.value) return;
    initialised = true;
    loading.value = true;
    try {
      session.value = await services.auth.session();
    } catch {
      session.value = {
        authenticated: false,
        user: null,
        must_change_password: false,
      };
    } finally {
      loading.value = false;
    }
  }

  async function login(username: string, password: string): Promise<Session> {
    loading.value = true;
    try {
      session.value = await services.auth.login({ username, password });
      return session.value;
    } finally {
      loading.value = false;
    }
  }

  async function logout(): Promise<void> {
    await services.auth.logout();
    session.value = {
      authenticated: false,
      user: null,
      must_change_password: false,
    };
  }

  async function changePassword(
    currentPassword: string,
    newPassword: string,
  ): Promise<void> {
    await services.auth.changePassword({
      current_password: currentPassword,
      new_password: newPassword,
    });
    session.value = {
      authenticated: false,
      user: null,
      must_change_password: false,
    };
  }

  function clear(): void {
    session.value = {
      authenticated: false,
      user: null,
      must_change_password: false,
    };
    initialised = true;
  }

  return {
    session,
    loading,
    user,
    authenticated,
    mustChangePassword,
    isAdmin,
    initialize,
    login,
    logout,
    changePassword,
    clear,
  };
});
