import { ref } from "vue";
import { defineStore } from "pinia";

const STORAGE_KEY = "reader:show-translation";

function initial(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

export const useLanguageStore = defineStore("language", () => {
  const showTranslation = ref(initial());

  function toggle() {
    showTranslation.value = !showTranslation.value;
    try {
      localStorage.setItem(STORAGE_KEY, showTranslation.value ? "1" : "0");
    } catch {
      // 隐私模式下仅保留当前会话选择。
    }
  }

  return { showTranslation, toggle };
});
