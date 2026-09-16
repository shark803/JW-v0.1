<script setup lang="ts">
/** 通用页面占位组件：统一标题 + 说明 + 内容插槽，便于各模块快速搭建。 */
defineProps<{
  title: string
  description?: string
}>()
</script>

<template>
  <section class="page">
    <header class="page__header">
      <h1 class="page__title">{{ title }}</h1>
      <p v-if="description" class="page__desc">{{ description }}</p>
    </header>
    <div class="page__body">
      <slot>
        <div class="placeholder">模块开发中 —— 详见 PRD 与 docs/architecture.md</div>
      </slot>
    </div>
  </section>
</template>

<style scoped>
.page__header {
  margin-bottom: 16px;
}
.page__title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--color-text);
}
.page__desc {
  margin: 4px 0 0;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.page__body {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 20px;
  min-height: 200px;
}
.placeholder {
  color: var(--color-text-tertiary);
  font-size: 14px;
}
</style>
