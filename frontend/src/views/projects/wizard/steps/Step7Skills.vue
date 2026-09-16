<script setup lang="ts">
import { computed } from 'vue'
import { useProjectWizardStore } from '@/stores/projectWizard'

const store = useProjectWizardStore()

// 按语言栈推荐 Skills（PRD §16.6）。这里依步骤 8 选择的语言给出推荐。
const recommendations = computed(() => {
  const byLang: Record<string, string[]> = {
    java: ['Java Spring Boot Bug 修复', 'JUnit/Mockito 单测生成', '后端代码 Review', '安全编码检查'],
    node: ['Bug 修复', 'Jest/Vitest 单测', '类型检查', '依赖风险 Review'],
    python: ['Bug 修复', 'pytest 单测', 'FastAPI 接口生成', 'ruff/mypy Review'],
    go: ['Bug 修复', 'go test 单测', '并发风险 Review', '错误处理规范'],
  }
  return byLang[store.form.language] ?? ['PR 描述生成', '代码 Review', 'CI 失败分析']
})
</script>

<template>
  <el-alert type="info" :closable="false" show-icon style="margin-bottom: 12px">
    <template #title>语言栈：{{ store.form.language }} —— 推荐如下 Skills，所需工具需在环境包/沙箱白名单内</template>
  </el-alert>

  <el-checkbox-group v-model="store.form.selectedSkills" class="skill-list">
    <el-checkbox v-for="s in recommendations" :key="s" :value="s" class="skill-item">{{ s }}</el-checkbox>
  </el-checkbox-group>

  <el-form label-width="96px" label-position="right" style="max-width: 560px; margin-top: 16px">
    <el-form-item label="测试框架">
      <el-input v-model="store.form.testFramework" placeholder="如 JUnit5 / pytest / Vitest" />
    </el-form-item>
    <el-form-item label="规范文档">
      <el-input v-model="store.form.standardDocs" placeholder="绑定的研发规范集合，可选" />
    </el-form-item>
  </el-form>
</template>

<style scoped>
.skill-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.skill-item {
  height: auto;
}
</style>
