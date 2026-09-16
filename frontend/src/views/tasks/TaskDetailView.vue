<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { taskApi } from '@/api/tasks'
import type { AgentTaskDetail, ChangedFile, OpenCodeSyncedSession, RepoCommit, TaskGitLabState } from '@/types'
import DiffViewer from '@/components/common/DiffViewer.vue'
import {
  changeTypeMeta,
  planStatusMeta,
  riskMeta,
  taskModeMeta,
  taskStatusMeta,
  taskTypeLabel,
} from '@/utils/taskMeta'

const route = useRoute()
const router = useRouter()
const taskId = route.params.id as string

const loading = ref(false)
const acting = ref(false)
const task = ref<AgentTaskDetail | null>(null)
const activeTab = ref('overview')
const activeFile = ref(0)

const isHosted = computed(() => task.value?.mode === 'hosted')

// ---- 实时 GitLab 状态（协调模式核心）----
const glState = ref<TaskGitLabState | null>(null)
const glLoading = ref(false)

async function loadGitlabState() {
  if (!task.value) return
  glLoading.value = true
  try {
    glState.value = await taskApi.gitlabState(task.value.id)
    // 状态可能被后端按 GitLab 派生回写，刷新本地展示
    if (glState.value && task.value) task.value.status = glState.value.derivedStatus
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    ElMessage.warning(`读取 GitLab 状态失败：${detail ?? '确认项目已绑定可访问的 GitLab'}`)
  } finally {
    glLoading.value = false
  }
}

// 协调模式的变更取自实时 GitLab compare；托管模式取自任务存储的执行产物
const changedFiles = computed<ChangedFile[]>(() =>
  isHosted.value ? task.value?.changedFiles ?? [] : glState.value?.changedFiles ?? [],
)

// ---- 关联提交 ----
const commits = ref<RepoCommit[]>([])
const commitsLoading = ref(false)
const taskTrailer = computed(() => (task.value ? `JW-Task: ${task.value.id}` : ''))

async function loadCommits() {
  if (!task.value) return
  commitsLoading.value = true
  try {
    commits.value = await taskApi.commits(task.value.id)
  } catch {
    commits.value = []
    ElMessage.warning('读取关联提交失败：确认项目已绑定可访问的 GitLab')
  } finally {
    commitsLoading.value = false
  }
}

// ---- 关联会话 ----
const sessions = ref<OpenCodeSyncedSession[]>([])
const sessionsLoading = ref(false)
const sourceMeta: Record<string, string> = {
  opencode: 'OpenCode', pi: 'Pi', vscode: 'VSCode', cli: 'CLI', web: 'Web',
}

async function loadSessions() {
  if (!task.value) return
  sessionsLoading.value = true
  try {
    sessions.value = await taskApi.sessions(task.value.id)
  } catch {
    sessions.value = []
  } finally {
    sessionsLoading.value = false
  }
}

async function copyTrailer() {
  try {
    await navigator.clipboard.writeText(taskTrailer.value)
    ElMessage.success('已复制关联标记')
  } catch {
    ElMessage.error('复制失败')
  }
}

function onTabChange(name: string | number) {
  if (name === 'commits') loadCommits()
  else if (name === 'sessions') loadSessions()
  else if (name === 'overview' || name === 'files') {
    if (!isHosted.value && !glState.value) loadGitlabState()
  }
}

// ---- 托管执行流转 ----
const planPending = computed(() => task.value?.plan.status === 'pending')
const canExecute = computed(
  () =>
    task.value?.plan.status === 'approved' &&
    (task.value?.status === 'SandboxPreparing' || task.value?.status === 'Failed'),
)
const canDeliver = computed(
  () =>
    isHosted.value &&
    (task.value?.status === 'DiffGenerated' || task.value?.status === 'WaitingForUserConfirmation'),
)
// 协调模式：有带 JW-Task 的提交且尚无进行中/已合并的 MR → 可创建 MR
const canCreateMr = computed(
  () =>
    !isHosted.value &&
    !!glState.value &&
    glState.value.commitCount > 0 &&
    !['opened', 'merged'].includes(glState.value.mr.state),
)

async function load() {
  loading.value = true
  try {
    task.value = await taskApi.get(taskId)
    activeTab.value = isHosted.value ? 'plan' : 'overview'
    if (!isHosted.value) loadGitlabState()
  } catch {
    ElMessage.error('加载任务详情失败')
  } finally {
    loading.value = false
  }
}

async function approve() {
  acting.value = true
  try {
    task.value = await taskApi.approvePlan(taskId)
    ElMessage.success('已批准执行计划')
  } catch {
    ElMessage.error('操作失败')
  } finally {
    acting.value = false
  }
}

async function reject() {
  try {
    await ElMessageBox.confirm('确认拒绝该执行计划？任务将被标记为已拒绝。', '拒绝计划', { type: 'warning' })
  } catch {
    return
  }
  acting.value = true
  try {
    task.value = await taskApi.rejectPlan(taskId)
    ElMessage.info('已拒绝执行计划')
  } catch {
    ElMessage.error('操作失败')
  } finally {
    acting.value = false
  }
}

async function execute() {
  acting.value = true
  const hint = ElMessage({ message: '执行中：隔离沙箱运行 build/test/lint，请稍候…', type: 'info', duration: 0 })
  try {
    task.value = await taskApi.execute(taskId)
    if (task.value?.status === 'Failed') ElMessage.warning('执行未完成，请查看执行日志')
    else {
      ElMessage.success('执行完成，已生成 Diff')
      activeTab.value = 'files'
    }
  } catch {
    ElMessage.error('执行失败')
  } finally {
    hint.close()
    acting.value = false
  }
}

async function applyBranch() {
  try {
    await ElMessageBox.confirm(
      `将把变更提交并推送到临时分支 ${task.value?.pr.branch}（不写保护分支）。`,
      '应用到分支',
      { type: 'warning' },
    )
  } catch {
    return
  }
  acting.value = true
  try {
    task.value = await taskApi.applyBranch(taskId)
    ElMessage.success('已应用到临时分支')
  } catch {
    ElMessage.error('应用到分支失败')
  } finally {
    acting.value = false
  }
}

async function downloadPatch() {
  try {
    await taskApi.downloadPatch(taskId)
  } catch {
    ElMessage.error('下载 Patch 失败')
  }
}

async function createPr() {
  acting.value = true
  try {
    task.value = await taskApi.createPr(taskId)
    ElMessage.success('PR/MR 已创建')
    if (!isHosted.value) loadGitlabState()
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    ElMessage.error(`创建 MR 失败：${detail ?? '确认项目已绑定可访问的 GitLab 且分支有提交'}`)
  } finally {
    acting.value = false
  }
}

const pipelineTagType = (s?: string | null) =>
  s === 'success' ? 'success' : s === 'failed' ? 'danger' : s ? 'warning' : 'info'
const mrTagType = (s: string) =>
  s === 'merged' ? 'success' : s === 'opened' ? 'warning' : s === 'closed' ? 'info' : 'info'

onMounted(load)
</script>

<template>
  <section v-loading="loading" class="detail">
    <el-page-header v-if="task" content="" @back="router.push('/tasks')">
      <template #content>
        <span class="title">Agent 任务 #{{ task.id }} · {{ taskTypeLabel[task.type] ?? task.type }}</span>
        <el-tag :type="taskModeMeta[task.mode]?.type ?? 'info'" size="small" effect="plain" style="margin-left: 8px">
          {{ taskModeMeta[task.mode]?.label ?? task.mode }}
        </el-tag>
      </template>
      <template #extra>
        <el-button v-if="!isHosted" size="small" :loading="glLoading" @click="loadGitlabState">刷新 GitLab 状态</el-button>
      </template>
    </el-page-header>

    <div v-if="task" class="meta">
      <el-descriptions :column="4" size="small" border>
        <el-descriptions-item label="项目">{{ task.projectName }}</el-descriptions-item>
        <el-descriptions-item label="目标分支">{{ task.branch }}</el-descriptions-item>
        <el-descriptions-item label="创建人">{{ task.creator }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="taskStatusMeta[task.status].type" disable-transitions>
            {{ taskStatusMeta[task.status].label }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="环境包">{{ task.environmentId }}</el-descriptions-item>
        <el-descriptions-item label="沙箱策略">{{ task.sandboxPolicyId }}</el-descriptions-item>
        <el-descriptions-item label="关联 Issue">{{ task.issueRef ?? '—' }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ task.createdAt }}</el-descriptions-item>
      </el-descriptions>
    </div>

    <el-tabs v-if="task" v-model="activeTab" class="tabs" @tab-change="onTabChange">
      <!-- 概览（协调模式：实时 GitLab 状态）-->
      <el-tab-pane v-if="!isHosted" label="概览" name="overview">
        <el-empty v-if="!glState && !glLoading" description="点击「刷新 GitLab 状态」拉取 MR / 流水线 / 分支状态" />
        <div v-else-if="glState" class="gl">
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="工作分支">{{ glState.workBranch || '—' }}</el-descriptions-item>
            <el-descriptions-item label="目标分支">{{ glState.targetBranch }}</el-descriptions-item>
            <el-descriptions-item label="关联提交数">{{ glState.commitCount }}</el-descriptions-item>
            <el-descriptions-item label="领先/落后">
              <span :class="{ ahead: glState.ahead > 0 }">↑{{ glState.ahead }}</span>
              <span :class="{ behind: glState.behind > 0 }" style="margin-left: 10px">↓{{ glState.behind }}</span>
              <span v-if="!glState.branchExists" class="muted"> · 分支不存在</span>
            </el-descriptions-item>
            <el-descriptions-item label="合并请求">
              <template v-if="glState.mr.exists">
                <el-tag :type="mrTagType(glState.mr.state)" size="small">{{ glState.mr.state }}</el-tag>
                <el-link v-if="glState.mr.webUrl" :href="glState.mr.webUrl" target="_blank" type="primary" style="margin-left: 8px">
                  !{{ glState.mr.iid }} {{ glState.mr.title }}
                </el-link>
                <span v-if="glState.mr.mergeStatus" class="muted"> · {{ glState.mr.mergeStatus }}</span>
              </template>
              <span v-else class="muted">尚无 MR</span>
            </el-descriptions-item>
            <el-descriptions-item label="审批">{{ glState.mr.approvals ?? '—' }}</el-descriptions-item>
            <el-descriptions-item label="流水线">
              <template v-if="glState.pipelineStatus">
                <el-tag :type="pipelineTagType(glState.pipelineStatus)" size="small">{{ glState.pipelineStatus }}</el-tag>
                <el-link v-if="glState.pipelineUrl" :href="glState.pipelineUrl" target="_blank" type="primary" style="margin-left: 8px">查看</el-link>
              </template>
              <span v-else class="muted">—</span>
            </el-descriptions-item>
          </el-descriptions>
        </div>
      </el-tab-pane>

      <!-- 任务描述 -->
      <el-tab-pane label="任务描述" name="description">
        <p class="para">{{ task.description }}</p>
        <p v-if="task.constraints" class="constraint">约束：{{ task.constraints }}</p>
      </el-tab-pane>

      <!-- 执行计划（仅托管）-->
      <el-tab-pane v-if="isHosted" name="plan">
        <template #label>执行计划</template>
        <div class="plan-head">
          <el-tag :type="planStatusMeta[task.plan.status].type" size="small">{{ planStatusMeta[task.plan.status].label }}</el-tag>
        </div>
        <ol class="plan-steps">
          <li v-for="(s, i) in task.plan.steps" :key="i">{{ s }}</li>
        </ol>
        <div class="plan-actions">
          <el-button type="primary" :loading="acting" :disabled="!planPending" @click="approve">批准执行</el-button>
          <el-button :loading="acting" :disabled="!planPending" @click="reject">拒绝</el-button>
          <el-button v-if="canExecute" type="success" :loading="acting" @click="execute">
            {{ task.status === 'Failed' ? '重新执行' : '开始执行' }}
          </el-button>
        </div>
      </el-tab-pane>

      <!-- 执行日志（仅托管）-->
      <el-tab-pane v-if="isHosted" label="执行日志" name="logs">
        <el-timeline>
          <el-timeline-item v-for="(log, i) in task.logs" :key="i" :timestamp="log.time" placement="top">
            <span class="log-stage">[{{ log.stage }}]</span> {{ log.message }}
            <el-tag v-if="log.exitCode === 0" type="success" size="small" effect="plain">exit 0</el-tag>
          </el-timeline-item>
        </el-timeline>
        <el-empty v-if="!task.logs.length" description="暂无日志" />
      </el-tab-pane>

      <!-- 文件变更（协调：实时 Diff；托管：执行产物）-->
      <el-tab-pane name="files">
        <template #label>变更<el-badge v-if="changedFiles.length" :value="changedFiles.length" class="tab-badge" /></template>
        <div v-if="changedFiles.length" class="files">
          <aside class="file-list">
            <button
              v-for="(f, i) in changedFiles" :key="f.path" class="file-item"
              :class="{ 'file-item--active': activeFile === i }" @click="activeFile = i"
            >
              <span class="file-symbol" :style="{ color: changeTypeMeta[f.changeType].color }">{{ changeTypeMeta[f.changeType].symbol }}</span>
              <span class="file-path">{{ f.path }}</span>
            </button>
          </aside>
          <div class="file-detail">
            <div class="file-summary">
              <span>{{ changedFiles[activeFile].summary }}</span>
              <el-tag :type="riskMeta[changedFiles[activeFile].risk].type" size="small">风险 {{ riskMeta[changedFiles[activeFile].risk].label }}</el-tag>
            </div>
            <DiffViewer :diff="changedFiles[activeFile].diff" />
          </div>
        </div>
        <el-empty v-else :description="isHosted ? '尚无文件变更（执行后生成）' : '工作分支相对目标分支暂无变更（刷新 GitLab 状态后显示真实 Diff）'" />
      </el-tab-pane>

      <!-- 测试结果（仅托管）-->
      <el-tab-pane v-if="isHosted" label="测试结果" name="tests">
        <el-table v-if="task.testResults.length" :data="task.testResults" size="small">
          <el-table-column prop="command" label="命令" min-width="280" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'passed' ? 'success' : 'danger'" size="small">{{ row.status }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="耗时" width="100">
            <template #default="{ row }">{{ (row.durationMs / 1000).toFixed(1) }}s</template>
          </el-table-column>
          <el-table-column prop="total" label="用例数" width="90" />
          <el-table-column prop="failed" label="失败数" width="90" />
        </el-table>
        <el-empty v-else description="尚未执行测试" />
      </el-tab-pane>

      <!-- 关联提交 -->
      <el-tab-pane label="关联提交" name="commits">
        <el-alert type="info" :closable="false" show-icon style="margin-bottom: 10px">
          <template #title>
            在提交信息中加入 <code class="trailer">{{ taskTrailer }}</code>
            <el-button link type="primary" size="small" @click="copyTrailer">复制</el-button>
            即可把 VSCode / CLI / OpenCode / Pi 的提交关联到本任务（跨所有分支自动匹配）。
          </template>
        </el-alert>
        <div class="commits-bar">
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
            <template #default="{ row }"><el-link :href="row.webUrl" target="_blank" type="primary">查看</el-link></template>
          </el-table-column>
        </el-table>
        <el-empty v-else :description="commitsLoading ? '加载中…' : '暂无关联提交（在提交信息带上上面的标记即可）'" />
      </el-tab-pane>

      <!-- 关联会话 -->
      <el-tab-pane label="关联会话" name="sessions">
        <div class="commits-bar">
          <span class="muted">通过 <code class="trailer">aic opencode/pi sync --task {{ task.id }}</code> 结构化关联的会话</span>
          <el-button size="small" :loading="sessionsLoading" @click="loadSessions" style="margin-left: 8px">刷新</el-button>
        </div>
        <el-table v-if="sessions.length" :data="sessions" size="small" style="margin-top: 8px">
          <el-table-column label="来源" width="100">
            <template #default="{ row }"><el-tag size="small" effect="plain">{{ sourceMeta[row.source] ?? row.source }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="title" label="会话" min-width="180" show-overflow-tooltip />
          <el-table-column prop="model" label="模型" width="150" show-overflow-tooltip />
          <el-table-column prop="user" label="用户" width="90" />
          <el-table-column prop="messageCount" label="消息" width="70" />
          <el-table-column prop="directory" label="工作目录" min-width="180" show-overflow-tooltip />
        </el-table>
        <el-empty v-else :description="sessionsLoading ? '加载中…' : '暂无关联会话（本机运行 aic sync --task 后出现）'" />
      </el-tab-pane>

      <!-- 审计 -->
      <el-tab-pane label="审计" name="audit">
        <el-table :data="task.audit" size="small">
          <el-table-column prop="time" label="时间" width="110" />
          <el-table-column prop="user" label="用户" width="120" />
          <el-table-column prop="event" label="事件" min-width="220" />
          <el-table-column label="风险" width="90">
            <template #default="{ row }">
              <el-tag :type="riskMeta[row.risk as keyof typeof riskMeta].type" size="small" effect="plain">
                {{ riskMeta[row.risk as keyof typeof riskMeta].label }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!task.audit.length" description="暂无审计记录" />
      </el-tab-pane>
    </el-tabs>

    <!-- 托管执行：Diff 确认交付区 -->
    <footer v-if="task && canDeliver" class="deliver">
      <span class="deliver-hint">变更已生成，待你确认交付方式：</span>
      <div class="spacer" />
      <el-button @click="applyBranch">应用到分支</el-button>
      <el-button @click="downloadPatch">下载 Patch</el-button>
      <el-button type="primary" :loading="acting" :disabled="task.pr.created" @click="createPr">
        {{ task.pr.created ? '已创建 PR' : '创建 PR' }}
      </el-button>
    </footer>

    <!-- 协调模式：从工作分支创建 MR -->
    <footer v-else-if="task && canCreateMr" class="deliver">
      <span class="deliver-hint">工作分支已有 {{ glState?.commitCount }} 个关联提交，可发起合并请求：</span>
      <div class="spacer" />
      <el-button type="primary" :loading="acting" @click="createPr">创建 MR</el-button>
    </footer>
  </section>
</template>

<style scoped>
.meta {
  margin: 16px 0;
}
.title {
  font-weight: 600;
}
.tabs {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 8px 20px 20px;
}
.para {
  color: var(--color-text);
}
.constraint {
  color: var(--color-text-secondary);
  font-size: 13px;
}
.gl .ahead {
  color: var(--color-success);
}
.gl .behind {
  color: var(--color-warning);
}
.muted {
  color: var(--color-text-tertiary);
  font-size: 12.5px;
}
.plan-head {
  margin-bottom: 8px;
}
.plan-steps {
  margin: 0 0 20px;
  padding-left: 20px;
  line-height: 2;
  color: var(--color-text);
}
.plan-actions {
  display: flex;
  gap: 8px;
}
.log-stage {
  color: var(--color-primary);
  font-family: var(--font-mono);
  margin-right: 4px;
}
.files {
  display: flex;
  gap: 16px;
}
.file-list {
  width: 280px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.file-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border: none;
  background: transparent;
  border-radius: var(--radius-md);
  cursor: pointer;
  text-align: left;
  font-size: 13px;
}
.file-item:hover {
  background: var(--color-bg);
}
.file-item--active {
  background: var(--color-primary-soft);
}
.file-symbol {
  font-family: var(--font-mono);
  font-weight: 700;
}
.file-path {
  word-break: break-all;
  color: var(--color-text);
}
.file-detail {
  flex: 1;
  min-width: 0;
}
.file-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.tab-badge {
  margin-left: 6px;
}
.deliver {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 16px;
  padding: 14px 20px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}
.deliver-hint {
  color: var(--color-text-secondary);
  font-size: 13px;
}
.deliver .spacer {
  flex: 1;
}
.commits-bar {
  display: flex;
  gap: 8px;
  align-items: center;
}
.trailer {
  font-family: var(--font-mono);
  background: var(--color-bg);
  padding: 1px 6px;
  border-radius: 4px;
  color: var(--color-primary);
}
</style>
