<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { projectApi } from '@/api/projects'
import { useAuthStore } from '@/stores/auth'
import type { Project, ProjectStatus } from '@/types'

const router = useRouter()
const auth = useAuthStore()
const loading = ref(false)
const projects = ref<Project[]>([])

// 仅项目管理员/管理员可删除项目（后端亦强制）
const canDelete = computed(() => ['project_admin', 'admin'].includes(auth.user?.role ?? ''))

const statusMeta: Record<
  ProjectStatus,
  { label: string; type: 'info' | 'warning' | 'success' | 'danger' }
> = {
  disabled: { label: '未启用', type: 'info' },
  gray: { label: '灰度中', type: 'warning' },
  enabled: { label: '已启用', type: 'success' },
  stopped: { label: '已停用', type: 'danger' },
}

async function load() {
  loading.value = true
  try {
    projects.value = await projectApi.list()
  } catch {
    ElMessage.error('加载项目列表失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function remove(row: Project) {
  try {
    await ElMessageBox.confirm(
      `确认删除项目「${row.name}」？仅解除平台侧登记，不会删除 GitLab 仓库。`,
      '删除项目',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger' },
    )
  } catch {
    return // 用户取消
  }
  try {
    await projectApi.remove(row.id)
    ElMessage.success('已删除')
    await load()
  } catch {
    ElMessage.error('删除失败')
  }
}
</script>

<template>
  <section class="page">
    <header class="page__header">
      <div>
        <h1 class="page__title">项目</h1>
      </div>
      <el-button type="primary" @click="router.push('/projects/new')">新建项目</el-button>
    </header>

    <el-table v-loading="loading" :data="projects" stripe style="width: 100%">
      <el-table-column prop="name" label="项目名称" min-width="160" />
      <el-table-column prop="repoUrl" label="仓库地址" min-width="240" show-overflow-tooltip />
      <el-table-column prop="defaultBranch" label="默认分支" width="120" />
      <el-table-column prop="owner" label="负责人" width="120" />
      <el-table-column label="AI 状态" width="120">
        <template #default="{ row }">
          <el-tag :type="statusMeta[row.status as ProjectStatus].type" disable-transitions>
            {{ statusMeta[row.status as ProjectStatus].label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="router.push(`/projects/${row.id}/config`)">
            配置
          </el-button>
          <el-button link type="primary" size="small" @click="router.push(`/projects/${row.id}`)">
            查看
          </el-button>
          <el-button v-if="canDelete" link type="danger" size="small" @click="remove(row as Project)">
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>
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
</style>
