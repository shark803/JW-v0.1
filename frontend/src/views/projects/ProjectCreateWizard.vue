<script setup lang="ts">
import { computed, markRaw, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { projectApi } from '@/api/projects'
import { useProjectWizardStore, WIZARD_STEPS } from '@/stores/projectWizard'
import Step1Repository from './wizard/steps/Step1Repository.vue'
import Step2BasicInfo from './wizard/steps/Step2BasicInfo.vue'
import Step3Permission from './wizard/steps/Step3Permission.vue'
import Step4CodeIndex from './wizard/steps/Step4CodeIndex.vue'
import Step5Knowledge from './wizard/steps/Step5Knowledge.vue'
import Step6AiFeatures from './wizard/steps/Step6AiFeatures.vue'
import Step7Skills from './wizard/steps/Step7Skills.vue'
import Step8BuildSandbox from './wizard/steps/Step8BuildSandbox.vue'
import Step9Confirm from './wizard/steps/Step9Confirm.vue'

const router = useRouter()
const store = useProjectWizardStore()
const submitting = ref(false)

const stepComponents = [
  Step1Repository,
  Step2BasicInfo,
  Step3Permission,
  Step4CodeIndex,
  Step5Knowledge,
  Step6AiFeatures,
  Step7Skills,
  Step8BuildSandbox,
  Step9Confirm,
].map(markRaw)

const currentComponent = computed(() => stepComponents[store.currentStep])
const isLast = computed(() => store.currentStep === WIZARD_STEPS.length - 1)

onMounted(() => store.reset())

/** 当前步骤的硬性校验，未通过则不允许下一步（PRD §6.3 校验规则）。 */
function validateStep(): boolean {
  const f = store.form
  if (store.currentStep === 0 && !f.selectedRepo) {
    ElMessage.warning('请先选择一个代码仓库')
    return false
  }
  if (store.currentStep === 1 && (!f.name || !f.key || !f.owner)) {
    ElMessage.warning('请填写项目名称、标识与负责人')
    return false
  }
  return true
}

function handleNext() {
  if (validateStep()) store.next()
}

async function handleSubmit() {
  const f = store.form
  if (!f.selectedRepo || !f.name || !f.key || !f.owner) {
    ElMessage.error('关键信息缺失，请返回补全')
    return
  }
  submitting.value = true
  try {
    const repo = f.selectedRepo
    const created = await projectApi.create({
      name: f.name,
      key: f.key,
      repoUrl: repo.httpUrl || `git@git.local:${repo.namespace}/${repo.name}.git`,
      defaultBranch: repo.defaultBranch,
      owner: f.owner,
      team: f.team || undefined,
      enableMode: f.enableMode,
      language: f.language,
    })
    ElMessage.success(`项目「${created.name}」已创建`)
    router.push('/projects')
  } catch (e: unknown) {
    // 一仓一项目：后端对已绑定仓库返回 409，直接展示其提示
    const err = e as { response?: { status?: number; data?: { detail?: string } } }
    if (err?.response?.status === 409) {
      ElMessage.error(err.response.data?.detail || '该 GitLab 仓库已被其他项目绑定')
    } else {
      ElMessage.error('创建失败，请确认后端服务可用')
    }
  } finally {
    submitting.value = false
  }
}

function handleCancel() {
  router.push('/projects')
}
</script>

<template>
  <section class="wizard">
    <header class="wizard__header">
      <h1 class="wizard__title">新建项目</h1>
    </header>

    <el-steps :active="store.currentStep" finish-status="success" align-center class="wizard__steps">
      <el-step v-for="s in WIZARD_STEPS" :key="s.title" :title="s.title" :description="s.desc" />
    </el-steps>

    <div class="wizard__body">
      <component :is="currentComponent" />
    </div>

    <footer class="wizard__footer">
      <el-button @click="handleCancel">取消</el-button>
      <div class="spacer" />
      <el-button v-if="store.currentStep > 0" @click="store.prev()">上一步</el-button>
      <el-button v-if="!isLast" type="primary" @click="handleNext">下一步</el-button>
      <el-button v-else type="primary" :loading="submitting" @click="handleSubmit">确认并创建</el-button>
    </footer>
  </section>
</template>

<style scoped>
.wizard__header {
  margin-bottom: 16px;
}
.wizard__title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}
.wizard__desc {
  margin: 4px 0 0;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.wizard__steps {
  margin-bottom: 24px;
}
.wizard__body {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 24px;
  min-height: 320px;
}
.wizard__footer {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 20px;
}
.wizard__footer .spacer {
  flex: 1;
}
</style>
