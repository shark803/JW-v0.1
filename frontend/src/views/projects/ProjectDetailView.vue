<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { projectApi, type ProjectBranch } from '@/api/projects'
import { repoApi } from '@/api/repo'
import { taskApi } from '@/api/tasks'
import { auditApi } from '@/api/audit'
import type { AgentTaskSummary, AuditEvent, Project, ProjectStatus, RepoCommit } from '@/types'
import { riskMeta, taskStatusMeta, taskTypeLabel } from '@/utils/taskMeta'

const route = useRoute()
const router = useRouter()
const projectId = route.params.id as string

const loading = ref(false)
const project = ref<Project | null>(null)
const activeTab = ref('overview')

const branches = ref<ProjectBranch[]>([])
const branchesLoaded = ref(false)
const branchError = ref('')

const tasks = ref<AgentTaskSummary[]>([])
const audit = ref<AuditEvent[]>([])

// 提交记录（真实 GitLab，含 VSCode 提交）
const commits = ref<RepoCommit[]>([])
const commitsRef = ref('')
const commitsLoading = ref(false)

const statusMeta: Record<ProjectStatus, { label: string; type: 'info' | 'warning' | 'success' | 'danger' }> = {
  disabled: { label: '未启用', type: 'info' },
  gray: { label: '灰度中', type: 'warning' },
  enabled: { label: '已启用', type: 'success' },
  stopped: { label: '已停用', type: 'danger' },
}

const projectTasks = computed(() =>
  tasks.value.filter((t) => t.projectId === projectId),
)

async function load() {
  loading.value = true
  try {
    project.value = await projectApi.get(projectId)
  } catch {
    ElMessage.error('加载项目详情失败')
  } finally {
    loading.value = false
  }
}

async function loadBranches() {
  if (branchesLoaded.value) return
  try {
    branches.value = await projectApi.branches(projectId)
  } catch (e: unknown) {
    branchError.value =
      (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
      '未接入 GitLab 或读取失败'
  } finally {
    branchesLoaded.value = true
  }
}

async function loadTasks() {
  try {
    tasks.value = await taskApi.list()
  } catch {
    /* 忽略 */
  }
}

async function loadAudit() {
  if (!project.value) return
  try {
    const page = await auditApi.events({ project: project.value.name })
    audit.value = page.items
  } catch {
    /* 无权限/失败 → 空态 */
  }
}

async function loadCommits() {
  if (!project.value) return
  if (!commitsRef.value) commitsRef.value = project.value.defaultBranch || 'main'
  commitsLoading.value = true
  try {
    // 分支列表顺带加载（供切换）
    if (!branchesLoaded.value) await loadBranches()
    commits.value = await repoApi.commits(projectId, commitsRef.value, 30)
  } catch {
    commits.value = []
    ElMessage.warning('读取提交失败：确认已接入 GitLab')
  } finally {
    commitsLoading.value = false
  }
}

function onTab(name: string | number) {
  if (name === 'branches') loadBranches()
  else if (name === 'tasks') loadTasks()
  else if (name === 'audit') loadAudit()
  else if (name === 'commits') loadCommits()
}

onMounted(load)
</script>

<template>
  <section v-loading="loading" class="detail">
    <el-page-header content="" @back="router.push('/projects')">
      <template #content>
        <span class="title">项目 · {{ project?.name ?? projectId }}</span>
      </template>
      <template #extra>
        <el-button type="primary" @click="router.push(`/projects/${projectId}/config`)">配置</el-button>
      </template>
    </el-page-header>

    <el-tabs v-if="project" v-model="activeTab" class="tabs" @tab-change="onTab">
      <!-- 概览 -->
      <el-tab-pane label="概览" name="overview">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="项目名称">{{ project.name }}</el-descriptions-item>
          <el-descriptions-item label="AI 状态">
            <el-tag :type="statusMeta[project.status].type" disable-transitions>
              {{ statusMeta[project.status].label }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="仓库地址" :span="2">{{ project.repoUrl }}</el-descriptions-item>
          <el-descriptions-item label="默认分支">{{ project.defaultBranch }}</el-descriptions-item>
          <el-descriptions-item label="负责人">{{ project.owner }}</el-descriptions-item>
          <el-descriptions-item label="团队">{{ project.team || '—' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ project.createdAt }}</el-descriptions-item>
          <el-descriptions-item label="环境包">{{ project.environmentId || '未绑定' }}</el-descriptions-item>
          <el-descriptions-item label="沙箱策略">{{ project.sandboxPolicyId || '未绑定' }}</el-descriptions-item>
        </el-descriptions>
      </el-tab-pane>

      <!-- 分支（真实 GitLab） -->
      <el-tab-pane label="分支" name="branches">
        <el-table v-if="branches.length" :data="branches" size="small">
          <el-table-column prop="name" label="分支" min-width="200">
            <template #default="{ row }">
              {{ row.name }}
              <el-tag v-if="row.default" size="small" type="success" effect="plain" style="margin-left: 6px">默认</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="commit" label="最新提交" width="160" />
        </el-table>
        <el-empty v-else :description="branchError || '无分支'" />
      </el-tab-pane>

      <!-- 提交记录（真实 GitLab，含 VSCode 提交） -->
      <el-tab-pane label="提交记录" name="commits">
        <div class="commits-bar">
          <el-select v-model="commitsRef" size="small" style="width: 220px" placeholder="分支" @change="loadCommits">
            <el-option v-for="b in branches" :key="b.name" :label="b.name" :value="b.name" />
          </el-select>
          <el-button size="small" :loading="commitsLoading" @click="loadCommits">刷新</el-button>
        </div>
        <el-table v-if="commits.length" :data="commits" size="small" style="margin-top: 8px">
          <el-table-column prop="id" label="提交" width="110" />
          <el-table-column prop="title" label="说明" min-width="280" show-overflow-tooltip />
          <el-table-column prop="author" label="作者" width="140" />
          <el-table-column prop="authoredAt" label="时间" width="180">
            <template #default="{ row }">{{ new Date(row.authoredAt).toLocaleString() }}</template>
          </el-table-column>
          <el-table-column label="" width="80">
            <template #default="{ row }">
              <el-link :href="row.webUrl" target="_blank" type="primary">查看</el-link>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-else :description="commitsLoading ? '加载中…' : '暂无提交（或未接入 GitLab）'" />
      </el-tab-pane>

      <!-- 相关任务 -->
      <el-tab-pane label="相关任务" name="tasks">
        <el-table
          v-if="projectTasks.length"
          :data="projectTasks"
          size="small"
          class="clickable"
          @row-click="(row: AgentTaskSummary) => router.push(`/tasks/${row.id}`)"
        >
          <el-table-column prop="id" label="任务 ID" width="130" />
          <el-table-column label="类型" width="120">
            <template #default="{ row }">{{ taskTypeLabel[row.type] ?? row.type }}</template>
          </el-table-column>
          <el-table-column prop="branch" label="分支" min-width="140" show-overflow-tooltip />
          <el-table-column label="状态" width="130">
            <template #default="{ row }">
              <el-tag :type="taskStatusMeta[row.status as keyof typeof taskStatusMeta].type" size="small">
                {{ taskStatusMeta[row.status as keyof typeof taskStatusMeta].label }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-else description="暂无相关任务" />
      </el-tab-pane>

      <!-- 审计 -->
      <el-tab-pane label="审计" name="audit">
        <el-table v-if="audit.length" :data="audit" size="small">
          <el-table-column prop="time" label="时间" width="190" />
          <el-table-column prop="user" label="用户" width="110" />
          <el-table-column prop="eventType" label="事件" min-width="150" />
          <el-table-column label="风险" width="80">
            <template #default="{ row }">
              <el-tag :type="riskMeta[row.risk as keyof typeof riskMeta].type" size="small" effect="plain">
                {{ riskMeta[row.risk as keyof typeof riskMeta].label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="detail" label="详情" min-width="220" show-overflow-tooltip />
        </el-table>
        <el-empty v-else description="暂无审计事件（或无查看权限）" />
      </el-tab-pane>
    </el-tabs>
  </section>
</template>

<style scoped>
.title {
  font-weight: 600;
}
.tabs {
  margin-top: 16px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 8px 20px 20px;
}
.clickable :deep(.el-table__row) {
  cursor: pointer;
}
.commits-bar {
  display: flex;
  gap: 8px;
  align-items: center;
}
</style>
