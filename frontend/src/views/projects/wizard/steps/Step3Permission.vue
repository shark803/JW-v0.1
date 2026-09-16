<script setup lang="ts">
import { useProjectWizardStore } from '@/stores/projectWizard'

const store = useProjectWizardStore()

const mappings = [
  { role: 'Owner / Maintainer', mapped: '项目管理员' },
  { role: 'Developer', mapped: '开发者' },
  { role: 'Reporter', mapped: '只读用户' },
]
</script>

<template>
  <el-form label-width="96px" label-position="right" style="max-width: 560px">
    <el-form-item label="权限来源">
      <el-radio-group v-model="store.form.permissionSource">
        <el-radio value="repo">继承代码仓库</el-radio>
        <el-radio value="repo_plus">仓库 + 额外白名单</el-radio>
      </el-radio-group>
    </el-form-item>
    <el-form-item label="同步方式">
      <el-select v-model="store.form.syncMode" style="width: 220px">
        <el-option label="继承仓库权限" value="inherit" />
        <el-option label="继承 + 额外白名单" value="inherit_plus" />
      </el-select>
    </el-form-item>
    <el-form-item label="同步频率">
      <el-input-number v-model="store.form.syncFrequencyHours" :min="1" :max="24" />
      <span class="hint">小时（任务执行前会实时校验）</span>
    </el-form-item>
  </el-form>

  <el-alert type="info" :closable="false" show-icon style="margin: 8px 0 12px">
    <template #title>平台权限不得放大代码仓库权限；同步失败时项目进入受限状态</template>
  </el-alert>

  <el-table :data="mappings" size="small" style="max-width: 420px">
    <el-table-column prop="role" label="代码平台角色" />
    <el-table-column prop="mapped" label="平台角色" />
  </el-table>
</template>

<style scoped>
.hint {
  margin-left: 10px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}
</style>
