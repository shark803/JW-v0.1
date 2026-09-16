<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { projectApi } from '@/api/projects'
import { environmentApi } from '@/api/environments'
import { sandboxApi } from '@/api/sandbox'
import { skillApi } from '@/api/skills'
import type {
  BuildEnvironmentSummary,
  Project,
  ProjectStatus,
  SandboxPolicySummary,
  SkillSummary,
} from '@/types'

const route = useRoute()
const router = useRouter()
const projectId = route.params.id as string

const loading = ref(false)
const saving = ref(false)
const project = ref<Project | null>(null)
const environments = ref<BuildEnvironmentSummary[]>([])
const sandboxes = ref<SandboxPolicySummary[]>([])
const skills = ref<SkillSummary[]>([])

const form = reactive({
  name: '',
  owner: '',
  team: '',
  defaultBranch: '',
  status: 'gray' as ProjectStatus,
  environmentId: '' as string,
  sandboxPolicyId: '' as string,
  skillIds: [] as string[],
})

const statusOptions: { label: string; value: ProjectStatus }[] = [
  { label: '未启用', value: 'disabled' },
  { label: '灰度中', value: 'gray' },
  { label: '已启用', value: 'enabled' },
  { label: '已停用', value: 'stopped' },
]

async function load() {
  loading.value = true
  try {
    const [p, envs, sbs, sks] = await Promise.all([
      projectApi.get(projectId),
      environmentApi.list().catch(() => []),
      sandboxApi.list().catch(() => []),
      skillApi.list().catch(() => []),
    ])
    project.value = p
    environments.value = envs
    sandboxes.value = sbs
    skills.value = sks
    form.name = p.name
    form.owner = p.owner
    form.team = p.team ?? ''
    form.defaultBranch = p.defaultBranch
    form.status = p.status
    form.environmentId = p.environmentId ?? ''
    form.sandboxPolicyId = p.sandboxPolicyId ?? ''
    form.skillIds = p.skillIds ?? []
  } catch {
    ElMessage.error('加载项目配置失败')
  } finally {
    loading.value = false
  }
}

async function save() {
  if (!form.name.trim() || !form.owner.trim()) {
    ElMessage.warning('请填写项目名称与负责人')
    return
  }
  saving.value = true
  try {
    await projectApi.update(projectId, {
      name: form.name,
      owner: form.owner,
      team: form.team,
      defaultBranch: form.defaultBranch,
      status: form.status,
      environmentId: form.environmentId || null,
      sandboxPolicyId: form.sandboxPolicyId || null,
      skillIds: form.skillIds,
    })
    ElMessage.success('配置已保存')
    router.push(`/projects/${projectId}`)
  } catch (e: unknown) {
    const status = (e as { response?: { status?: number } })?.response?.status
    ElMessage.error(status === 403 ? '权限不足（需项目管理员）' : '保存失败，请确认后端服务可用')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <section v-loading="loading" class="cfg">
    <el-page-header content="" @back="router.push(`/projects/${projectId}`)">
      <template #content>
        <span class="title">项目配置 · {{ project?.name ?? projectId }}</span>
      </template>
    </el-page-header>

    <div v-if="project" class="body">
      <el-form label-width="120px" label-position="right" style="max-width: 600px">
        <el-form-item label="项目名称" required>
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="仓库地址">
          <el-input :model-value="project.repoUrl" disabled />
        </el-form-item>
        <el-form-item label="默认分支">
          <el-input v-model="form.defaultBranch" />
        </el-form-item>
        <el-form-item label="负责人" required>
          <el-input v-model="form.owner" />
        </el-form-item>
        <el-form-item label="团队">
          <el-input v-model="form.team" placeholder="可选" />
        </el-form-item>
        <el-form-item label="AI 状态">
          <el-select v-model="form.status" style="width: 220px">
            <el-option v-for="s in statusOptions" :key="s.value" :label="s.label" :value="s.value" />
          </el-select>
        </el-form-item>

        <el-divider content-position="left">策略绑定</el-divider>
        <el-form-item label="环境包">
          <el-select v-model="form.environmentId" clearable placeholder="未绑定" style="width: 100%">
            <el-option
              v-for="e in environments"
              :key="e.id"
              :label="`${e.name}:${e.version}`"
              :value="e.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="沙箱策略">
          <el-select v-model="form.sandboxPolicyId" clearable placeholder="未绑定" style="width: 100%">
            <el-option v-for="p in sandboxes" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Skills">
          <el-select
            v-model="form.skillIds"
            multiple
            clearable
            collapse-tags
            collapse-tags-tooltip
            placeholder="选择该项目启用的 Skills"
            style="width: 100%"
          >
            <el-option
              v-for="sk in skills"
              :key="sk.id"
              :label="`${sk.name}（${sk.language}）`"
              :value="sk.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="治理 MCP">
          <el-input
            model-value="jingwei-fde（随 OpenCode 工作区自动注入，见开发者工作台）"
            disabled
          />
        </el-form-item>
        <el-alert
          type="info"
          :closable="false"
          show-icon
          title="环境包 / 沙箱 / Skills 绑定 = 该项目的统一策略；MCP 治理工具随工作区自动下发（Web/OpenCode/CLI 一致）"
          style="margin-bottom: 16px"
        />

        <el-form-item>
          <el-button type="primary" :loading="saving" @click="save">保存配置</el-button>
          <el-button @click="router.push(`/projects/${projectId}`)">取消</el-button>
        </el-form-item>
      </el-form>
    </div>
  </section>
</template>

<style scoped>
.title {
  font-weight: 600;
}
.body {
  margin-top: 16px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 24px;
}
</style>
