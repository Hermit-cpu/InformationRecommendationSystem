<script setup lang="ts">
import { onMounted, ref, watch } from "vue";

const props = withDefaults(
  defineProps<{
    open: boolean;
    title: string;
    dismissible?: boolean;
  }>(),
  { dismissible: true },
);

const emit = defineEmits<{
  close: [];
}>();

const dialog = ref<HTMLDialogElement | null>(null);
let trigger: HTMLElement | null = null;

function requestClose() {
  if (props.dismissible) emit("close");
}

function restoreTriggerFocus() {
  trigger?.focus();
  trigger = null;
}

function syncDialog(open: boolean) {
  const element = dialog.value;
  if (!element) return;

  if (open && !element.open) {
    trigger =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    element.showModal();
  } else if (!open && element.open) {
    element.close();
  }
}

onMounted(() => syncDialog(props.open));
watch(() => props.open, syncDialog);
</script>

<template>
  <dialog
    ref="dialog"
    class="app-dialog"
    role="dialog"
    :aria-label="title"
    @cancel.prevent="requestClose"
    @close="restoreTriggerFocus"
  >
    <div class="app-dialog__heading">
      <h2>{{ title }}</h2>
      <button
        v-if="dismissible"
        class="app-dialog__close"
        type="button"
        aria-label="关闭对话框"
        @click="requestClose"
      >
        <span aria-hidden="true">×</span>
      </button>
    </div>
    <div class="app-dialog__body">
      <slot />
    </div>
  </dialog>
</template>
