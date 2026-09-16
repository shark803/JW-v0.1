<script setup lang="ts">
import { useProjectWizardStore } from '@/stores/projectWizard'

const store = useProjectWizardStore()

const contextTypeOptions = [
  { label: '源码', value: 'source' },
  { label: 'README/文档', value: 'readme' },
  { label: 'API 定义', value: 'api' },
  { label: '测试代码', value: 'test' },
]
const indexTypeOptions = [
  { label: '符号索引', value: 'symbol' },
  { label: '语义索引', value: 'semantic' },
  { label: '关键词索引', value: 'keyword' },
]
</script>

<template>
  <el-form label-width="110px" label-position="right" style="max-width: 640px">
    <el-form-item label="索引分支">
      <el-select
        v-model="store.form.indexBranches"
        multiple
        filterable
        allow-create
        default-first-option
        style="width: 100%"
        placeholder="默认分支；可加 release/*"
      />
    </el-form-item>
    <el-form-item label="包含目录">
      <el-select v-model="store.form.includeDirs" multiple filterable allow-create default-first-option style="width: 100%" />
    </el-form-item>
    <el-form-item label="排除目录">
      <el-select v-model="store.form.excludeDirs" multiple filterable allow-create default-first-option style="width: 100%" />
    </el-form-item>
    <el-form-item label="排除文件">
      <el-select v-model="store.form.excludeFiles" multiple filterable allow-create default-first-option style="width: 100%" />
    </el-form-item>
    <el-form-item label="上下文类型">
      <el-checkbox-group v-model="store.form.contextTypes">
        <el-checkbox v-for="o in contextTypeOptions" :key="o.value" :value="o.value">{{ o.label }}</el-checkbox>
      </el-checkbox-group>
    </el-form-item>
    <el-form-item label="索引类型">
      <el-checkbox-group v-model="store.form.indexTypes">
        <el-checkbox v-for="o in indexTypeOptions" :key="o.value" :value="o.value">{{ o.label }}</el-checkbox>
      </el-checkbox-group>
    </el-form-item>
    <el-form-item label="密钥扫描">
      <el-switch v-model="store.form.secretScan" />
      <span class="hint">命中密钥/凭证的内容不进入模型上下文</span>
    </el-form-item>
  </el-form>
</template>

<style scoped>
.hint {
  margin-left: 10px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}
</style>
