<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { statsApi } from '@/api/stats'
import type { AgentTaskSummary, OverviewResponse, RecentProject } from '@/types'
import { taskStatusMeta, taskTypeLabel } from '@/utils/taskMeta'

const router = useRouter()
const loading = ref(false)
const data = ref<OverviewResponse | null>(null)

const cards = computed(() => {
  const c = data.value?.counts
  return [
    { key: 'projects', label: '我的项目', value: c?.myProjects ?? 0, link: '/projects' },
    { key: 'tasks', label: 'AI 任务', value: c?.aiTasks ?? 0, link: '/tasks' },
    { key: 'pending', label: '待审批', value: c?.pendingApprovals ?? 0, link: '/tasks', warn: true },
    { key: 'abnormal', label: '异常项目', value: c?.abnormalProjects ?? 0, link: '/projects', danger: true },
  ]
})

const aiStatusMeta: Record<string, { label: string; type: 'info' | 'warning' | 'success' | 'danger' }> = {
  disabled: { label: '未启用', type: 'info' },
  gray: { label: '灰度中', type: 'warning' },
  enabled: { label: '已启用', type: 'success' },
  stopped: { label: '已停用', type: 'danger' },
}
const indexStatusLabel: Record<string, string> = {
  normal: '索引正常',
  indexing: '索引中',
  partial_failed: '部分失败',
  failed: '索引失败',
  unconfigured: '未配置',
}
const sandboxStatusLabel: Record<string, string> = {
  normal: '沙箱正常',
  unconfigured: '未配置',
  env_unavailable: '环境不可用',
}

async function load() {
  loading.value = true
  try {
    data.value = await statsApi.overview()
  } catch {
    ElMessage.error('加载首页概览失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

function openProject() {
  router.push('/projects')
}
function openTask(row: AgentTaskSummary) {
  router.push(`/tasks/${row.id}`)
}

/** HomeAlert.level → el-alert 的 type（el-alert 用 error 而非 danger）。 */
function alertType(level: 'info' | 'warning' | 'danger'): 'info' | 'warning' | 'error' {
  return level === 'danger' ? 'error' : level
}

onMounted(load)
</script>

<template>
  <section v-loading="loading" class="home">
    <h1 class="home__title">首页工作台</h1>

    <!-- 概览卡片 -->
    <div class="cards">
      <button v-for="c in cards" :key="c.key" class="card" @click="router.push(c.link)">
        <span class="card__value" :class="{ 'card__value--warn': c.warn, 'card__value--danger': c.danger && c.value > 0 }">
          {{ c.value }}
        </span>
        <span class="card__label">{{ c.label }}</span>
      </button>
    </div>

    <div class="grid">
      <!-- 最近项目 -->
      <div class="panel">
        <div class="panel__head">
          <span class="panel__title">最近项目</span>
          <el-button link type="primary" size="small" @click="openProject">全部</el-button>
        </div>
        <el-table :data="data?.recentProjects ?? []" size="small" @row-click="openProject">
          <el-table-column prop="name" label="项目" min-width="140" />
          <el-table-column label="AI 状态" width="100">
            <template #default="{ row }">
              <el-tag :type="aiStatusMeta[(row as RecentProject).aiStatus]?.type ?? 'info'" size="small">
                {{ aiStatusMeta[(row as RecentProject).aiStatus]?.label ?? row.aiStatus }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="索引" width="100">
            <template #default="{ row }">{{ indexStatusLabel[(row as RecentProject).indexStatus] ?? row.indexStatus }}</template>
          </el-table-column>
          <el-table-column label="沙箱" width="110">
            <template #default="{ row }">{{ sandboxStatusLabel[(row as RecentProject).sandboxStatus] ?? row.sandboxStatus }}</template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!loading && !data?.recentProjects.length" :image-size="56" description="暂无项目" />
      </div>

      <!-- 我的 AI 任务 -->
      <div class="panel">
        <div class="panel__head">
          <span class="panel__title">我的 AI 任务</span>
          <el-button link type="primary" size="small" @click="router.push('/tasks')">全部</el-button>
        </div>
        <el-table :data="data?.myTasks ?? []" size="small" class="clickable" @row-click="openTask">
          <el-table-column label="类型" width="110">
            <template #default="{ row }">{{ taskTypeLabel[row.type] ?? row.type }}</template>
          </el-table-column>
          <el-table-column prop="branch" label="分支" min-width="120" show-overflow-tooltip />
          <el-table-column label="状态" width="130">
            <template #default="{ row }">
              <el-tag :type="taskStatusMeta[row.status as keyof typeof taskStatusMeta].type" size="small">
                {{ taskStatusMeta[row.status as keyof typeof taskStatusMeta].label }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!loading && !data?.myTasks.length" :image-size="56" description="暂无任务" />
      </div>
    </div>

    <!-- 异常提醒 -->
    <div class="panel">
      <div class="panel__head">
        <span class="panel__title">异常提醒</span>
      </div>
      <div v-if="data?.alerts.length" class="alerts">
        <el-alert
          v-for="(a, i) in data.alerts"
          :key="i"
          :type="alertType(a.level)"
          :title="a.title"
          :closable="false"
          show-icon
        >
          <template #default>
            <el-button link type="primary" size="small" @click="router.push(a.link)">{{ a.action }}</el-button>
          </template>
        </el-alert>
      </div>
      <el-empty v-else :image-size="56" description="暂无异常" />
    </div>
  </section>
</template>

<style scoped>
.home__title {
  margin: 0 0 16px;
  font-size: 20px;
  font-weight: 600;
}
.cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 20px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  text-align: left;
}
.card:hover {
  border-color: var(--color-primary-light-5, #92b1f5);
}
.card__value {
  font-size: 30px;
  font-weight: 700;
  color: var(--color-primary);
  line-height: 1;
}
.card__value--warn {
  color: var(--color-warning);
}
.card__value--danger {
  color: var(--color-danger);
}
.card__label {
  font-size: 13px;
  color: var(--color-text-secondary);
}
.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
}
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 16px 18px;
}
.panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.panel__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}
.clickable :deep(.el-table__row) {
  cursor: pointer;
}
.alerts {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
