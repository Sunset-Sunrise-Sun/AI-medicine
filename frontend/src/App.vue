<template>
  <div class="app-shell">
    <header class="site-header">
      <RouterLink to="/" class="brand">AI+医学双模态辅助分析平台</RouterLink>
      <span class="badge">研究演示原型</span>
    </header>
    <main class="page">
      <RouterView />
    </main>
    <footer class="site-footer">
      本平台为研究演示原型，不构成临床诊断，不输出综合患病概率。
    </footer>
  </div>
</template>

<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>
