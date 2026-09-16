<script setup lang="ts">
import { useProjectWizardStore } from '@/stores/projectWizard'

const store = useProjectWizardStore()

const languages = [
  { label: 'Java', value: 'java' },
  { label: 'Node.js', value: 'node' },
  { label: 'Python', value: 'python' },
  { label: 'Go', value: 'go' },
  { label: '.NET', value: 'dotnet' },
  { label: 'C/C++', value: 'cpp' },
]

// 演示用环境包；接入环境包中心后改为后端列表（PRD §8.4）。
const envOptions = [
  { id: 'env_java_maven_jdk17_132', label: 'java-maven-jdk17 : 1.3.2' },
  { id: 'env_node_20_210', label: 'node-pnpm-20 : 2.1.0' },
  { id: 'env_python_311_105', label: 'python-wheelhouse-3.11 : 1.0.5' },
]
</script>

<template>
  <el-form label-width="110px" label-position="right" style="max-width: 640px">
    <el-form-item label="语言栈">
      <el-select v-model="store.form.language" style="width: 220px">
        <el-option v-for="l in languages" :key="l.value" :label="l.label" :value="l.value" />
      </el-select>
    </el-form-item>
    <el-form-item label="构建环境包">
      <el-select v-model="store.form.environmentId" clearable placeholder="选择已注册环境包" style="width: 100%">
        <el-option v-for="e in envOptions" :key="e.id" :label="e.label" :value="e.id" />
      </el-select>
    </el-form-item>
    <el-form-item label="依赖缓存">
      <el-input v-model="store.form.dependencyCache" placeholder="如 maven-cache-2026.06，可选" />
    </el-form-item>
    <el-form-item label="构建命令">
      <el-input v-model="store.form.buildCommand" />
    </el-form-item>
    <el-form-item label="测试命令">
      <el-input v-model="store.form.testCommand" />
    </el-form-item>
    <el-form-item label="Lint 命令">
      <el-input v-model="store.form.lintCommand" />
    </el-form-item>

    <el-divider content-position="left">沙箱策略</el-divider>

    <el-form-item label="沙箱模式">
      <el-radio-group v-model="store.form.sandboxMode">
        <el-radio value="light-container">轻量容器沙箱</el-radio>
        <el-radio value="local-isolated">本机隔离工作区</el-radio>
      </el-radio-group>
    </el-form-item>
    <el-form-item label="网络策略">
      <el-switch
        v-model="store.form.allowPublicNetwork"
        active-text="允许公网"
        inactive-text="禁止公网"
        inline-prompt
      />
    </el-form-item>
    <el-form-item label="内网白名单">
      <el-select v-model="store.form.allowInternalHosts" multiple filterable allow-create default-first-option style="width: 100%" />
    </el-form-item>
    <el-form-item label="命令白名单">
      <el-select v-model="store.form.commandWhitelist" multiple filterable allow-create default-first-option style="width: 100%" />
    </el-form-item>
    <el-form-item label="资源限制">
      <div class="resources">
        <span>CPU</span>
        <el-input-number v-model="store.form.resources.cpu" :min="1" :max="32" size="small" />
        <span>内存(GB)</span>
        <el-input-number v-model="store.form.resources.memoryGb" :min="1" :max="128" size="small" />
        <span>磁盘(GB)</span>
        <el-input-number v-model="store.form.resources.diskGb" :min="5" :max="500" size="small" />
        <span>超时(分)</span>
        <el-input-number v-model="store.form.resources.timeoutMinutes" :min="5" :max="240" size="small" />
      </div>
    </el-form-item>
  </el-form>

  <el-alert type="warning" :closable="false" show-icon>
    <template #title>需要构建的 Agent 任务必须绑定可用环境包；沙箱默认禁止公网</template>
  </el-alert>
</template>

<style scoped>
.resources {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
</style>
