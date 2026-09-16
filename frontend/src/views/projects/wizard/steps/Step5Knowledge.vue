<script setup lang="ts">
import { useProjectWizardStore } from '@/stores/projectWizard'

const store = useProjectWizardStore()

// 演示用集合；接入知识库连接器后改为后端检索（PRD §15.3）。
const collectionOptions = ['payment-api', 'backend-rule', 'arch-wiki', 'runbook', 'security-spec']
</script>

<template>
  <el-form label-width="110px" label-position="right" style="max-width: 640px">
    <el-form-item label="知识库连接器">
      <el-select v-model="store.form.knowledgeConnector" clearable placeholder="选择已注册连接器" style="width: 100%">
        <el-option label="架构 Wiki" value="arch-wiki" />
        <el-option label="研发规范库" value="backend-rule" />
        <el-option label="接口文档库" value="api-doc" />
      </el-select>
    </el-form-item>
    <el-form-item label="文档集合">
      <el-select
        v-model="store.form.collections"
        multiple
        filterable
        placeholder="仅展示有权限的集合"
        style="width: 100%"
      >
        <el-option v-for="c in collectionOptions" :key="c" :label="c" :value="c" />
      </el-select>
    </el-form-item>
    <el-form-item label="权限模式">
      <el-radio-group v-model="store.form.permissionMode">
        <el-radio value="inherit_kb">继承知识库</el-radio>
        <el-radio value="inherit_project">继承项目</el-radio>
        <el-radio value="dual">双重校验（推荐）</el-radio>
      </el-radio-group>
    </el-form-item>
    <el-form-item label="topK">
      <el-input-number v-model="store.form.topK" :min="1" :max="50" />
    </el-form-item>
    <el-form-item label="重排序 rerank">
      <el-switch v-model="store.form.rerank" />
    </el-form-item>
    <el-form-item label="代码/文档权重">
      <el-radio-group v-model="store.form.codeDocWeight">
        <el-radio value="code">偏代码</el-radio>
        <el-radio value="balanced">均衡</el-radio>
        <el-radio value="doc">偏文档</el-radio>
      </el-radio-group>
    </el-form-item>
  </el-form>

  <el-alert type="info" :closable="false" show-icon style="margin-top: 4px">
    <template #title>不绑定知识库也可继续；绑定后开发者问答可勾选文档来源</template>
  </el-alert>
</template>
