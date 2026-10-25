<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Swiper, SwiperSlide } from "swiper/vue";
import type { Swiper as SwiperInstance } from "swiper";
import { Autoplay, EffectFade } from "swiper/modules";
import { ArrowRight, Eye, EyeOff, ShieldCheck } from "@lucide/vue";
import { useAuthStore } from "../../stores/auth";
import { DEMO_ACCOUNTS } from "../../services/demo-accounts";
import "swiper/css";
import "swiper/css/effect-fade";
import mountain from "../../assets/login/mountain.webp";
import city from "../../assets/login/city.webp";
import libraryHall from "../../assets/login/library-hall.webp";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const username = ref("");
const password = ref("");
const showPassword = ref(false);
const error = ref<string | null>(null);
const submitting = ref(false);
const activeSlide = ref(0);
const swiperRef = ref<SwiperInstance | null>(null);
const reduceMotion =
  typeof window !== "undefined" &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const slides = [
  {
    src: mountain,
    alt: "山谷晨雾中独立远眺的人影",
    credit: "Bailey Zindel · Unsplash",
  },
  {
    src: city,
    alt: "河流与城市天际线，船只在晨光中航行",
    credit: "Unsplash",
  },
  {
    src: libraryHall,
    alt: "环形书架与剧场式阅读厅",
    credit: "Dina D · Unsplash",
  },
];
const swiperModules = [Autoplay, EffectFade];
const autoplay = reduceMotion
  ? false
  : { delay: 6500, disableOnInteraction: false, pauseOnMouseEnter: true };

const notice = computed(() => {
  if (typeof route.query.changed === "string")
    return "密码已更新，请重新登录。";
  if (route.query.expired === "1") {
    return "会话已失效。重新登录后会返回原站内页面，登录地址不会被记录为返回目标。";
  }
  return null;
});

const demoAccounts = DEMO_ACCOUNTS;
const demoKey = ref("");
const isMockData = import.meta.env.VITE_DATA_MODE === "mock";

function safeReturnTo(): string {
  const value =
    typeof route.query.returnTo === "string" ? route.query.returnTo : "/";
  return value.startsWith("/") &&
    !value.startsWith("//") &&
    !value.startsWith("/login")
    ? value
    : "/";
}

function onSwiper(swiper: SwiperInstance) {
  swiperRef.value = swiper;
}

function onSlideChange() {
  activeSlide.value = swiperRef.value?.realIndex ?? 0;
}

function goToSlide(index: number) {
  activeSlide.value = index;
  if (!swiperRef.value) return;
  if (reduceMotion) swiperRef.value.slideTo(index);
  else swiperRef.value.slideToLoop(index);
}

function applyDemo() {
  const account = demoAccounts.find((item) => item.username === demoKey.value);
  if (!account) return;
  username.value = account.username;
  password.value = account.password;
}

async function submit() {
  error.value = null;
  if (!username.value.trim() || !password.value) {
    error.value = isMockData ? "请输入模拟账号和密码。" : "请输入账号和密码。";
    return;
  }
  submitting.value = true;
  try {
    const session = await auth.login(username.value, password.value);
    const returnTo = safeReturnTo();
    await router.replace(
      returnTo === "/" && session.user?.roles.includes("admin")
        ? { name: "admin-overview" }
        : returnTo,
    );
  } catch {
    error.value = isMockData
      ? "模拟账号或密码不正确。"
      : "账号或密码不正确，请确认后重试。";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="login-page">
    <Swiper
      class="login-background"
      :modules="swiperModules"
      effect="fade"
      :fade-effect="{ crossFade: true }"
      :speed="1400"
      :loop="!reduceMotion"
      :autoplay="autoplay"
      allow-touch-move
      @swiper="onSwiper"
      @slide-change="onSlideChange"
    >
      <SwiperSlide v-for="slide in slides" :key="slide.src">
        <img :src="slide.src" :alt="slide.alt" />
      </SwiperSlide>
    </Swiper>
    <div class="login-scrim" aria-hidden="true"></div>

    <div class="login-shell">
      <header class="login-brand">
        <p class="login-brand__mark">THE READER</p>
        <p class="login-brand__sub">新闻阅读 · 独立观察</p>
      </header>

      <main class="login-card">
        <div class="login-card__top">
          <p class="login-card__eyebrow">
            <ShieldCheck :size="13" aria-hidden="true" />
            {{ isMockData ? "READER ACCESS · 模拟环境" : "READER ACCESS" }}
          </p>
          <h1>登录</h1>
          <p class="login-card__intro">
            汇集多来源英文报道，在同一工作区完成发现、阅读、整理与回顾。
          </p>
        </div>

        <p v-if="notice" class="login-notice" role="status">{{ notice }}</p>
        <form class="login-form" @submit.prevent="submit">
          <label class="login-field">
            <span>账号</span>
            <input
              v-model="username"
              name="username"
              autocomplete="username"
              :placeholder="isMockData ? 'reader-a' : '输入账号'"
            />
          </label>
          <div class="login-field">
            <label for="login-password">密码</label>
            <div class="login-field__control">
              <input
                id="login-password"
                v-model="password"
                name="password"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="current-password"
                :placeholder="isMockData ? '输入模拟密码' : '输入密码'"
              />
              <button
                type="button"
                :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                :aria-pressed="showPassword"
                @click="showPassword = !showPassword"
              >
                <EyeOff v-if="showPassword" :size="16" aria-hidden="true" />
                <Eye v-else :size="16" aria-hidden="true" />
              </button>
            </div>
          </div>
          <p v-if="error" class="login-error" role="alert">{{ error }}</p>
          <button class="login-submit" type="submit" :disabled="submitting">
            {{ submitting ? "正在登录…" : "登录" }}
            <ArrowRight v-if="!submitting" :size="17" aria-hidden="true" />
          </button>
        </form>

        <section
          v-if="isMockData"
          class="login-demo"
          aria-labelledby="demo-title"
        >
          <div class="login-demo__heading">
            <h2 id="demo-title">固定模拟身份</h2>
            <span>点击填入</span>
          </div>
          <label class="login-demo__select">
            <span class="reader-sr-only">选择模拟身份</span>
            <select v-model="demoKey" @change="applyDemo">
              <option value="">选择身份并填入</option>
              <option
                v-for="account in demoAccounts"
                :key="account.username"
                :value="account.username"
              >
                {{ account.label }}（{{ account.username }}）
              </option>
            </select>
          </label>
        </section>

        <p class="login-card__foot">
          {{
            isMockData
              ? "模拟演示，不连接真实账号系统。页面内容均为固定虚构数据。"
              : "账号由管理员开通；首次登录需修改临时密码。"
          }}
        </p>
      </main>

      <footer class="login-footer">
        <div class="login-dots" aria-label="登录背景图片">
          <button
            v-for="(slide, index) in slides"
            :key="slide.credit"
            type="button"
            :aria-label="`显示背景 ${index + 1}`"
            :aria-current="activeSlide === index ? 'true' : undefined"
            @click="goToSlide(index)"
          />
        </div>
        <p>{{ slides[activeSlide]?.credit }}</p>
      </footer>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  position: relative;
  display: grid;
  min-height: 100svh;
  overflow: hidden;
  isolation: isolate;
  background: #0c2232;
}
.login-background {
  position: absolute;
  z-index: -3;
  inset: 0;
  width: 100%;
  height: 100%;
}
.login-background :deep(.swiper-wrapper),
.login-background :deep(.swiper-slide) {
  height: 100%;
}
.login-background :deep(img) {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center;
  transform: scale(1.02);
}
.login-background :deep(.swiper-slide-active img) {
  animation: login-drift 9s ease-out both;
}
.login-scrim {
  position: absolute;
  z-index: -2;
  inset: 0;
  background:
    linear-gradient(
      90deg,
      rgba(6, 20, 31, 0.82) 0%,
      rgba(9, 29, 43, 0.5) 45%,
      rgba(8, 24, 36, 0.42) 100%
    ),
    linear-gradient(0deg, rgba(6, 20, 31, 0.72), transparent 45%);
}
.login-scrim::after {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(
    rgba(255, 255, 255, 0.07) 0.6px,
    transparent 0.6px
  );
  background-size: 4px 4px;
  content: "";
  opacity: 0.28;
}
.login-shell {
  position: relative;
  display: flex;
  width: min(100%, 1480px);
  min-height: 100svh;
  margin-inline: auto;
  padding: clamp(24px, 4vw, 52px) clamp(20px, 5vw, 72px);
  align-items: center;
  justify-content: flex-end;
}
.login-brand {
  position: absolute;
  top: clamp(28px, 4vw, 52px);
  left: clamp(24px, 5vw, 72px);
  color: #fff;
}
.login-brand__mark {
  margin: 0;
  font-size: clamp(1.3rem, 2vw, 1.8rem);
  font-weight: 850;
  letter-spacing: -0.035em;
}
.login-brand__sub {
  margin-top: 5px;
  color: rgba(255, 255, 255, 0.72);
  font-size: 0.72rem;
  letter-spacing: 0.08em;
}
.login-card {
  width: min(100%, 340px);
  max-height: calc(100svh - 2 * clamp(20px, 4vw, 48px));
  overflow-y: auto;
  padding: clamp(20px, 2.4vw, 24px);
  border: 1px solid rgba(255, 255, 255, 0.44);
  border-radius: 7px;
  background: rgba(242, 247, 248, 0.7);
  box-shadow:
    0 28px 70px rgba(2, 13, 22, 0.32),
    inset 0 1px 0 rgba(255, 255, 255, 0.5);
  backdrop-filter: blur(24px) saturate(1.16);
  scrollbar-width: thin;
}
.login-card__eyebrow {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-bottom: 8px;
  color: var(--color-accent);
  font-size: 0.64rem;
  font-weight: 750;
  letter-spacing: 0.12em;
}
.login-card h1 {
  margin-bottom: 7px;
  font-size: clamp(1.65rem, 2.5vw, 2rem);
  letter-spacing: -0.045em;
}
.login-card__intro {
  margin-bottom: 16px;
  color: var(--color-muted);
  font-size: 0.75rem;
  line-height: 1.55;
}
.login-notice,
.login-error {
  margin: 0 0 16px;
  padding: 10px 12px;
  border-left: 2px solid var(--color-accent);
  background: var(--color-info);
  color: var(--color-muted);
  font-size: 0.78rem;
  line-height: 1.55;
}
.login-error {
  border-left-color: #a43e3e;
  background: #fbf1f0;
  color: #8d3030;
}
.login-form {
  display: grid;
  gap: 11px;
}
.login-field {
  display: grid;
  gap: 6px;
}
.login-field > span,
.login-field > label {
  color: var(--color-ink);
  font-size: 0.76rem;
  font-weight: 700;
}
.login-field__control {
  position: relative;
}
.login-field input {
  width: 100%;
  height: 38px;
  padding: 8px 11px;
  border: 1px solid var(--color-line);
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.86);
  color: var(--color-ink);
  font-size: 0.86rem;
}
.login-field__control input {
  padding-right: 42px;
}
.login-field input:focus {
  border-color: var(--color-accent);
  outline: none;
  box-shadow: 0 0 0 3px rgba(8, 127, 140, 0.12);
}
.login-field__control button {
  position: absolute;
  top: 50%;
  right: 4px;
  display: grid;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--color-muted);
  cursor: pointer;
  place-items: center;
  transform: translateY(-50%);
}
.login-field__control button:hover {
  background: rgba(8, 127, 140, 0.08);
  color: var(--color-accent);
}
.login-field__control button:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 1px;
}
.login-submit {
  display: inline-flex;
  height: 39px;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 4px;
  border: 0;
  border-radius: 4px;
  background: var(--color-accent);
  color: #fff;
  font-size: 0.86rem;
  font-weight: 750;
}
.login-submit:hover:not(:disabled) {
  background: var(--color-ink);
}
.login-submit:disabled {
  cursor: wait;
  opacity: 0.6;
}
.login-demo {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--color-line);
}
.login-demo__heading {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 8px;
}
.login-demo__heading h2 {
  margin: 0;
  font-size: 0.73rem;
}
.login-demo__heading span {
  color: var(--color-muted);
  font-size: 0.66rem;
}
.login-demo__select select {
  width: 100%;
  height: 34px;
  padding: 5px 8px;
  border: 1px solid rgba(18, 43, 61, 0.12);
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.56);
  color: var(--color-ink);
  font-size: 0.72rem;
}
.login-card__foot {
  margin: 14px 0 0;
  color: var(--color-muted);
  font-size: 0.62rem;
  line-height: 1.55;
}
.login-footer {
  position: absolute;
  right: clamp(24px, 5vw, 72px);
  bottom: clamp(24px, 4vw, 46px);
  left: clamp(24px, 5vw, 72px);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  color: rgba(255, 255, 255, 0.72);
  font-size: 0.64rem;
}
.login-footer p {
  margin: 0;
}
.login-dots {
  display: flex;
  gap: 8px;
}
.login-dots button {
  width: 28px;
  height: 3px;
  padding: 0;
  border: 0;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.28);
}
.login-dots button[aria-current="true"] {
  background: #fff;
}
@keyframes login-drift {
  from {
    transform: scale(1.02);
  }
  to {
    transform: scale(1.09);
  }
}
@media (max-width: 900px) {
  .login-shell {
    justify-content: center;
    padding-top: 100px;
    padding-bottom: 72px;
  }
  .login-brand {
    top: 28px;
  }
  .login-footer {
    bottom: 18px;
  }
  .login-footer > p {
    display: none;
  }
}
@media (max-width: 560px) {
  .login-page {
    min-height: 100dvh;
  }
  .login-shell {
    padding: 82px 16px 50px;
  }
  .login-brand {
    left: 16px;
  }
  .login-card {
    width: 100%;
    max-height: none;
    padding: 22px 18px;
    border-radius: 6px;
  }
  .login-field input {
    height: 42px;
  }
  .login-submit {
    height: 44px;
  }
  .login-demo__heading span {
    display: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .login-background :deep(.swiper-slide-active img) {
    animation: none;
  }
}
</style>
