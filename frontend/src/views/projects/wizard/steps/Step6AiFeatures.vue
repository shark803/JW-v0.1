<script setup lang="ts">
import { useProjectWizardStore } from '@/stores/projectWizard'
import type { AiFeatureFlags } from '@/views/projects/wizard/types'

const store = useProjectWizardStore()

type RiskLevel = 'low' | 'mid' | 'high'
const riskMeta: Record<RiskLevel, { label: string; type: 'success' | 'warning' | 'danger' }> = {
  low: { label: '低', type: 'success' },
  mid: { label: '中', type: 'warning' },
  high: { label: '高', type: 'danger' },
}

const featureDefs: { key: keyof AiFeatureFlags; label: string; risk: RiskLevel }[] = [
  { key: 'codeChat', label: '代码问答', risk: 'low' },
  { key: 'codeExplain', label: '代码解释', risk: 'low' },
  { key: 'codeGen', label: '代码生成', risk: 'mid' },
  { key: 'unitTest', label: '单测生成', risk: 'mid' },
  { key: 'bugFix', label: 'Bug 修复', risk: 'high' },
  { key: 'multiFileRefactor', label: '多文件重构', risk: 'high' },
  { key: 'createPR', label: '创建 PR/MR', risk: 'high' },
  { key: 'docQa', label: '文档知识库问答', risk: 'low' },
  { key: 'skillTask', label: 'Skill 驱动任务', risk: 'mid' },
]
</script>

<template>
  <h4 class="block-title">基础与 Agent 能力</h4>
  <div class="feature-grid">
    <div v-for="f in featureDefs" :key="f.key" class="feature-cell">
      <el-switch v-model="store.form.features[f.key]" />
      <span class="feature-label">{{ f.label }}</span>
      <el-tag :type="riskMeta[f.risk].type" size="small" effect="plain">{{ riskMeta[f.risk].label }}</el-tag>
    </div>
  </div>

  <h4 class="block-title">风险控制</h4>
  <el-form label-width="0">
    <el-checkbox v-model="store.form.riskControl.planApprovalRequired">Agent 执行前必须展示计划</el-checkbox>
    <el-checkbox v-model="store.form.riskControl.diffApprovalRequired">修改代码前需要用户确认</el-checkbox>
    <el-checkbox v-model="store.form.riskControl.prApprovalRequired">创建 PR 前需要用户确认</el-checkbox>
    <el-checkbox v-model="store.form.riskControl.allowAutoCi">允许 Agent 自动触发 CI</el-checkbox>
  </el-form>

  <el-alert type="warning" :closable="false" show-icon style="margin-top: 8px">
    <template #title>高风险能力默认需要人工确认；自动 Merge 首版不提供</template>
  </el-alert>
</template>

<style scoped>
.block-title {
  margin: 4px 0 12px;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}
.feature-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px 20px;
  margin-bottom: 20px;
}
.feature-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}
.feature-label {
  flex: 1;
  color: var(--color-text);
}
</style>
