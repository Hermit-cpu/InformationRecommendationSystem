import { createApp } from "vue";
import { createPinia } from "pinia";
import ReaderLayout from "./ReaderLayout.vue";
import router from "./router";
import "../styles/tokens.css";
import "../styles/base.css";
import "../styles/reader.css";

createApp(ReaderLayout).use(createPinia()).use(router).mount("#app");
