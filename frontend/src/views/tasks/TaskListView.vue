<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { taskApi, type TaskListParams } from '@/api/tasks'
import { projectApi } from '@/api/projects'
import type { AgentTaskStatus, AgentTaskSummary, Project, TaskMode } from '@/types'
import { taskModeMeta, taskStatusMeta, taskTypeLabel } from '@/utils/taskMeta'

const router = useRouter()
const loading = ref(false)
const tasks = ref<AgentTaskSummary[]>([])
const projects = ref<Project[]>([])

// —— 筛选 ——
const filters = reactive<{ projectId: string; status: string; mode: string; q: string; pendingOnly: boolean }>({
  projectId: '',
  status: '',
  mode: '',
  q: '',
  pendingOnly: false,
})
const statusOptions = (Object.keys(taskStatusMeta) as AgentTaskStatus[]).map((s) => ({
  value: s,
  label: taskStatusMeta[s].label,
}))
const pendingCount = computed(() => tasks.value.filter((t) => t.actionable).length)

async function load() {
  loading.value = true
  try {
    const params: TaskListParams = {}
    if (filters.projectId) params.projectId = filters.projectId
    if (filters.status) params.status = filters.status
    if (filters.mode) params.mode = filters.mode
    if (filters.q.trim()) params.q = filters.q.trim()
    if (filters.pendingOnly) params.pendingOnly = true
    tasks.value = await taskApi.list(params)
  } catch {
    ElMessage.error('加载任务列表失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

// 下拉/开关即时刷新；搜索框走防抖
watch(
  () => [filters.projectId, filters.status, filters.mode, filters.pendingOnly],
  load,
)
let searchTimer: number | undefined
watch(
  () => filters.q,
  () => {
    window.clearTimeout(searchTimer)
    searchTimer = window.setTimeout(load, 300)
  },
)

function resetFilters() {
  filters.projectId = ''
  filters.status = ''
  filters.mode = ''
  filters.q = ''
  filters.pendingOnly = false
}

function open(row: AgentTaskSummary) {
  router.push(`/tasks/${row.id}`)
}

function rowClass({ row }: { row: AgentTaskSummary }): string {
  return row.actionable ? 'row-actionable' : ''
}

// —— 新建任务对话框 ——
const dialogVisible = ref(false)
const submitting = ref(false)
const form = reactive<{ projectId: string; type: string; mode: TaskMode; branch: string; description: string }>({
  projectId: '',
  type: 'bugfix',
  mode: 'coordination',
  branch: 'main',
  description: '',
})
const typeOptions = [
  { value: 'bugfix', label: 'Bug 修复' },
  { value: 'unittest', label: '单测生成' },
  { value: 'refactor', label: '重构' },
  { value: 'ci_fix', label: 'CI 失败分析' },
  { value: 'review', label: '代码 Review' },
  { value: 'doc_gen', label: '文档生成' },
]

async function ensureProjects() {
  if (!projects.value.length) {
    try {
      projects.value = await projectApi.list()
    } catch {
      ElMessage.error('加载项目失败')
    }
  }
}

async function openDialog() {
  await ensureProjects()
  if (projects.value.length) form.projectId = projects.value[0].id
  dialogVisible.value = true
}

async function submit() {
  if (!form.projectId) return ElMessage.warning('请选择项目')
  if (!form.description.trim()) return ElMessage.warning('请填写任务描述')
  submitting.value = true
  try {
    const task = await taskApi.create({
      projectId: form.projectId,
      type: form.type,
      mode: form.mode,
      branch: form.branch || 'main',
      description: form.description.trim(),
    })
    ElMessage.success(`已创建任务 ${task.id}`)
    dialogVisible.value = false
    form.description = ''
    router.push(`/tasks/${task.id}`)
  } catch {
    ElMessage.error('创建任务失败')
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  await ensureProjects()
  await load()
})
</script>

<template>
  <section class="page">
    <header class="page__header">
      <div>
        <h1 class="page__title">AI 任务</h1>
        <p class="page__desc">按你的角色可见；待处理任务置顶、最新在前。协调模式状态镜像 GitLab，托管模式平台容器执行。</p>
      </div>
      <el-button type="primary" @click="openDialog">新建任务</el-button>
    </header>

    <!-- 筛选工具栏 -->
    <div class="toolbar">
      <el-select v-model="filters.projectId" placeholder="全部项目" clearable filterable style="width: 180px">
        <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
      <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 140px">
        <el-option v-for="s in statusOptions" :key="s.value" :label="s.label" :value="s.value" />
      </el-select>
      <el-select v-model="filters.mode" placeholder="全部模式" clearable style="width: 130px">
        <el-option label="协调" value="coordination" />
        <el-option label="平台执行" value="hosted" />
      </el-select>
      <el-input
        v-model="filters.q"
        placeholder="搜索任务 ID / 项目 / 分支 / 创建人"
        clearable
        style="width: 240px"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-checkbox v-model="filters.pendingOnly" border>
        仅待我处理<span v-if="pendingCount" class="pending-n">（{{ pendingCount }}）</span>
      </el-checkbox>
      <el-button text @click="resetFilters">重置</el-button>
    </div>

    <el-table
      v-loading="loading"
      :data="tasks"
      stripe
      style="width: 100%"
      :row-class-name="rowClass"
      @row-click="(row) => open(row as unknown as AgentTaskSummary)"
      class="clickable"
    >
      <el-table-column prop="id" label="任务 ID" width="120" />
      <el-table-column label="类型" width="100">
        <template #default="{ row }">{{ taskTypeLabel[row.type] ?? row.type }}</template>
      </el-table-column>
      <el-table-column label="模式" width="90">
        <template #default="{ row }">
          <el-tag :type="taskModeMeta[row.mode as TaskMode]?.type ?? 'info'" size="small" effect="plain" disable-transitions>
            {{ taskModeMeta[row.mode as TaskMode]?.label ?? row.mode }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="projectName" label="项目" min-width="120" />
      <el-table-column prop="branch" label="分支" min-width="120" show-overflow-tooltip />
      <el-table-column prop="creator" label="创建人" width="90" />
      <el-table-column label="状态" width="150">
        <template #default="{ row }">
          <el-tag :type="taskStatusMeta[row.status as AgentTaskStatus].type" disable-transitions>
            {{ taskStatusMeta[row.status as AgentTaskStatus].label }}
          </el-tag>
          <el-tag v-if="row.actionable" type="danger" size="small" effect="dark" style="margin-left: 4px">待处理</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="createdAt" label="创建时间" width="170">
        <template #default="{ row }">{{ new Date(row.createdAt).toLocaleString() }}</template>
      </el-table-column>
      <el-table-column label="操作" width="80" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click.stop="open(row as unknown as AgentTaskSummary)">查看</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="没有符合条件的任务" />
      </template>
    </el-table>

    <el-dialog v-model="dialogVisible" title="新建 AI 任务" width="540px">
      <el-form :model="form" label-width="90px">
        <el-form-item label="项目">
          <el-select v-model="form.projectId" placeholder="选择项目" style="width: 100%">
            <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="form.type" style="width: 100%">
            <el-option v-for="t in typeOptions" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="模式">
          <el-radio-group v-model="form.mode">
            <el-radio value="coordination">协调（client-side，推荐）</el-radio>
            <el-radio value="hosted">平台执行（容器，需 Docker）</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="目标分支">
          <el-input v-model="form.branch" placeholder="main" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="任务目标 / 问题描述" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">创建</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.page__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
}
.page__title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}
.page__desc {
  margin: 4px 0 0;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.pending-n {
  color: var(--color-danger);
}
.clickable :deep(.el-table__row) {
  cursor: pointer;
}
.clickable :deep(.row-actionable) {
  background: var(--color-primary-soft);
}
.clickable :deep(.row-actionable:hover > td) {
  background: var(--color-primary-soft);
}
</style>
