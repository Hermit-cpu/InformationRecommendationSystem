<script setup lang="ts">
import SiteFooter from "../components/SiteFooter.vue";
import SiteHeader from "../components/SiteHeader.vue";
</script>

<template>
  <div class="reader-shell">
    <a class="reader-skip-link" href="#reader-content">跳到正文</a>
    <SiteHeader />
    <main id="reader-content" class="reader-main" tabindex="-1">
      <div class="reader-wrap">
        <RouterView />
      </div>
    </main>
    <SiteFooter />
  </div>
</template>
