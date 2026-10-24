import { onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

export function useUnsavedGuard(isDirty: () => boolean) {
  const router = useRouter();
  const dialogOpen = ref(false);
  let pendingPath: string | null = null;
  let allowLeave = false;

  function beforeUnload(event: BeforeUnloadEvent) {
    if (!isDirty()) return;
    event.preventDefault();
    event.returnValue = "";
  }

  const removeGuard = router.beforeEach((to) => {
    if (!isDirty() || allowLeave) return true;
    pendingPath = to.fullPath;
    dialogOpen.value = true;
    return false;
  });

  onMounted(() => window.addEventListener("beforeunload", beforeUnload));
  onBeforeUnmount(() => {
    removeGuard();
    window.removeEventListener("beforeunload", beforeUnload);
  });

  function confirmLeave() {
    allowLeave = true;
    dialogOpen.value = false;
    if (pendingPath) void router.push(pendingPath);
    pendingPath = null;
  }

  function cancelLeave() {
    dialogOpen.value = false;
    pendingPath = null;
  }

  return { dialogOpen, confirmLeave, cancelLeave };
}
