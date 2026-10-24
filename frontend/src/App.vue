<script setup lang="ts">
import { onBeforeUnmount, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "./stores/auth";
import { useReaderStore } from "./stores/reader";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const reader = useReaderStore();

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
</script>

<template>
  <RouterView />
</template>
