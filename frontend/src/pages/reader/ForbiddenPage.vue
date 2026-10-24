<script setup lang="ts">
import { useRouter } from "vue-router";

const router = useRouter();
</script>

<template>
  <section class="ui-page reader-not-found">
    <p class="reader-not-found__code">403</p>
    <p class="ui-eyebrow">ACCESS LIMITED</p>
    <h1>当前账号不能进入这个工作区</h1>
    <p>
      该入口仅向管理员角色开放。前端隐藏入口不等于真实权限，接入后端后仍由服务端逐次检查。
    </p>
    <button class="ui-button" type="button" @click="router.push('/me')">
      返回我的
    </button>
  </section>
</template>
