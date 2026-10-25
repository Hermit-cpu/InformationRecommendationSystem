<script setup lang="ts">
import { isMockData } from "../services/data-mode";
</script>

<template>
  <footer class="site-footer">
    <div class="site-footer__inner reader-wrap">
      <div>
        <p class="site-footer__title">THE READER · 新闻阅读</p>
        <p class="site-footer__note">
          {{
            isMockData
              ? "阅读端模拟演示。所有报道、推荐理由、个人数据和 AI 内容均为固定虚构内容，不构成现实新闻、事实判断或真实模型结果。"
              : "报道来自管理员登记的 RSS/Atom 来源，摘要与原文链接按来源许可展示；推荐为规则基线，AI 功能尚未接入。"
          }}
        </p>
      </div>
      <nav class="site-footer__nav" aria-label="页尾导航">
        <RouterLink to="/">阅读首页</RouterLink>
        <RouterLink to="/discover">发现报道</RouterLink>
        <RouterLink to="/favorites">收藏</RouterLink>
        <RouterLink to="/notes">笔记</RouterLink>
        <RouterLink to="/me">我的</RouterLink>
      </nav>
    </div>
  </footer>
</template>
