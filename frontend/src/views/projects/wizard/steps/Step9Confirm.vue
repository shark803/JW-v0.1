<script setup lang="ts">
import { computed } from 'vue'
import { useProjectWizardStore } from '@/stores/projectWizard'

const store = useProjectWizardStore()
const f = store.form

const enabledFeatures = computed(() =>
  Object.entries(f.features)
    .filter(([, v]) => v)
    .map(([k]) => k),
)

// 启用前关键校验（PRD §6.3 校验规则）
const checks = computed(() => [
  { label: '已选择代码仓库', ok: !!f.selectedRepo },
  { label: '项目名称 / 标识 / 负责人已填写', ok: !!f.name && !!f.key && !!f.owner },
  { label: '已设置索引分支', ok: f.indexBranches.length > 0 },
  {
    label: '需要构建的能力已绑定环境包',
    ok: !(f.features.bugFix || f.features.unitTest) || !!f.environmentId,
  },
])
</script>

<template>
  <div class="checks">
    <div v-for="c in checks" :key="c.label" class="check-row">
      <el-icon v-if="c.ok" color="var(--color-success)"><CircleCheck /></el-icon>
      <el-icon v-else color="var(--color-warning)"><Warning /></el-icon>
      <span :class="{ 'check--bad': !c.ok }">{{ c.label }}</span>
    </div>
  </div>

  <el-descriptions title="配置摘要" :column="2" border style="margin-top: 16px">
    <el-descriptions-item label="项目名称">{{ f.name || '—' }}</el-descriptions-item>
    <el-descriptions-item label="项目标识">{{ f.key || '—' }}</el-descriptions-item>
    <el-descriptions-item label="代码仓库">
      {{ f.selectedRepo ? `${f.selectedRepo.namespace}/${f.selectedRepo.name}` : '—' }}
    </el-descriptions-item>
    <el-descriptions-item label="默认分支">{{ f.selectedRepo?.defaultBranch || '—' }}</el-descriptions-item>
    <el-descriptions-item label="负责人">{{ f.owner || '—' }}</el-descriptions-item>
    <el-descriptions-item label="团队">{{ f.team || '—' }}</el-descriptions-item>
    <el-descriptions-item label="语言栈">{{ f.language }}</el-descriptions-item>
    <el-descriptions-item label="环境包">{{ f.environmentId || '未绑定' }}</el-descriptions-item>
    <el-descriptions-item label="知识库集合">
      {{ f.collections.length ? f.collections.join('、') : '未绑定' }}
    </el-descriptions-item>
    <el-descriptions-item label="启用能力数">{{ enabledFeatures.length }}</el-descriptions-item>
    <el-descriptions-item label="已选 Skills" :span="2">
      {{ f.selectedSkills.length ? f.selectedSkills.join('、') : '—' }}
    </el-descriptions-item>
  </el-descriptions>

  <el-form label-width="96px" label-position="right" style="margin-top: 16px">
    <el-form-item label="启用方式">
      <el-radio-group v-model="store.form.enableMode">
        <el-radio value="enabled">立即启用</el-radio>
        <el-radio value="gray">灰度启用</el-radio>
        <el-radio value="disabled">暂不启用</el-radio>
      </el-radio-group>
    </el-form-item>
  </el-form>
</template>

<style scoped>
.checks {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.check-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.check--bad {
  color: var(--color-warning);
}
</style>
