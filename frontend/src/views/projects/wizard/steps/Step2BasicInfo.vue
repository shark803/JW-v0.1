<script setup lang="ts">
import { useProjectWizardStore } from '@/stores/projectWizard'

const store = useProjectWizardStore()
</script>

<template>
  <el-form label-width="96px" label-position="right" style="max-width: 560px">
    <el-form-item label="项目名称" required>
      <el-input v-model="store.form.name" placeholder="平台中显示的项目名" />
    </el-form-item>
    <el-form-item label="项目标识" required>
      <el-input v-model="store.form.key" placeholder="全局唯一，建议小写中划线" />
    </el-form-item>
    <el-form-item label="负责人" required>
      <el-input v-model="store.form.owner" placeholder="默认成为项目管理员" />
    </el-form-item>
    <el-form-item label="所属团队">
      <el-input v-model="store.form.team" placeholder="可选" />
    </el-form-item>
    <el-form-item label="灰度范围">
      <el-input v-model="store.form.grayScope" placeholder="如：仅 payment 团队，可选" />
    </el-form-item>
    <el-form-item label="项目描述">
      <el-input v-model="store.form.description" type="textarea" :rows="3" />
    </el-form-item>
  </el-form>
</template>
