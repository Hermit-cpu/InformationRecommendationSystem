<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import ChangePasswordDialog from "./components/ChangePasswordDialog.vue";
import { useAuthStore } from "./stores/auth";
import { useReaderStore } from "./stores/reader";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const reader = useReaderStore();
const passwordOpen = computed(() =>
  Boolean(auth.mustChangePassword || auth.passwordDialogOpen),
);

function onUnauthorized() {
  if (route.name === "login") return;
  const returnTo = route.fullPath;
  auth.clear();
  reader.reset();
  void router.replace({
    name: "login",
    query: { returnTo, expired: "1" },
  });
}

onMounted(() => window.addEventListener("reader:unauthorized", onUnauthorized));
onBeforeUnmount(() =>
  window.removeEventListener("reader:unauthorized", onUnauthorized),
);

async function handleForcedSignout() {
  await auth.logout();
  reader.reset();
  await router.replace({ name: "login" });
}
</script>

<template>
  <RouterView />
  <ChangePasswordDialog
    v-if="passwordOpen"
    :open="passwordOpen"
    :forced="auth.mustChangePassword"
    @close="auth.closePasswordDialog()"
    @signout="handleForcedSignout"
  />
</template>
