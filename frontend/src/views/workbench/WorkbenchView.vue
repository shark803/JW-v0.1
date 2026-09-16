<script setup lang="ts">
import DevWorkspace from './DevWorkspace.vue'

/** 开发者工作台：统一开发工作区（代码 + 提交 + 知识库 + 代码 Agent），Agent 选择与联动均在此一屏内完成。 */
</script>

<template>
  <section class="wb">
    <header class="wb__header">
      <h1 class="wb__title">开发者工作台</h1>
    </header>
    <DevWorkspace />
  </section>
</template>

<style scoped>
.wb__header {
  margin-bottom: 12px;
}
.wb__title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}
</style>
