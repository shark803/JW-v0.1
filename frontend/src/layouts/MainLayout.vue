<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import type { Role } from '@/types'

const router = useRouter()
const auth = useAuthStore()

/** 一级导航 + 角色可见性（PRD §5.1 / §5.2）。system_admin 可见全部。 */
const navItems: { to: string; label: string; roles: Role[] }[] = [
  { to: '/home', label: '首页', roles: ['system_admin', 'project_admin', 'developer', 'reviewer', 'auditor', 'viewer'] },
  { to: '/projects', label: '项目管理', roles: ['system_admin', 'project_admin'] },
  { to: '/tasks', label: '子任务管理', roles: ['system_admin', 'project_admin', 'developer', 'reviewer'] },
  { to: '/workbench', label: '开发者工作台', roles: ['system_admin', 'project_admin', 'developer'] },
  { to: '/environments', label: '环境包', roles: ['system_admin'] },
  { to: '/sandbox', label: '沙箱策略', roles: ['system_admin'] },
  { to: '/knowledge', label: '知识库联动', roles: ['system_admin', 'project_admin'] },
  { to: '/skills', label: 'Skills', roles: ['system_admin', 'project_admin'] },
  { to: '/audit', label: '审计', roles: ['system_admin', 'project_admin', 'auditor'] },
  { to: '/stats', label: '统计', roles: ['system_admin', 'project_admin', 'auditor'] },
  { to: '/settings', label: '系统设置', roles: ['system_admin'] },
  { to: '/integrations', label: '集成接入', roles: ['system_admin', 'project_admin', 'developer'] },
  { to: '/users', label: '用户管理', roles: ['system_admin'] },
]

const roleLabel: Record<Role, string> = {
  system_admin: '系统管理员',
  project_admin: '项目管理员',
  developer: '开发者',
  reviewer: 'Reviewer',
  auditor: '审计员',
  viewer: '只读用户',
}

const visibleNav = computed(() => {
  const r = auth.role
  if (!r) return []
  if (r === 'system_admin') return navItems
  return navItems.filter((i) => i.roles.includes(r))
})

async function logout() {
  try {
    await ElMessageBox.confirm('确认退出登录？', '登出', { type: 'warning' })
  } catch {
    return
  }
  await auth.logout()
  ElMessage.success('已退出登录')
  router.replace('/login')
}
</script>

<template>
  <div class="layout">
    <aside class="sider">
      <div class="brand">精卫 FDE平台</div>
      <nav class="nav">
        <RouterLink
          v-for="item in visibleNav"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          active-class="nav-item--active"
        >
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>

    <div class="main">
      <header class="topbar">
        <div class="spacer" />
        <el-dropdown v-if="auth.user" trigger="click">
          <span class="user">
            {{ auth.user.displayName }}
            <el-tag size="small" effect="plain" style="margin-left: 6px">
              {{ roleLabel[auth.user.role] }}
            </el-tag>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </header>
      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  height: 100%;
}

.sider {
  width: var(--sider-width);
  background: var(--color-surface);
  border-right: 1px solid var(--color-border);
  display: flex;
  flex-direction: column;
}

.brand {
  height: var(--header-height);
  display: flex;
  align-items: center;
  padding: 0 20px;
  font-weight: 600;
  color: var(--color-text);
  border-bottom: 1px solid var(--color-border);
}

.nav {
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.nav-item {
  padding: 9px 12px;
  border-radius: var(--radius-md);
  color: var(--color-text-secondary);
  font-size: 14px;
}

.nav-item:hover {
  background: var(--color-bg);
  color: var(--color-text);
}

.nav-item--active {
  background: var(--color-primary-soft);
  color: var(--color-primary);
  font-weight: 500;
}

.main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.topbar {
  height: var(--header-height);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
  display: flex;
  align-items: center;
  padding: 0 20px;
}

.spacer {
  flex: 1;
}

.user {
  color: var(--color-text-secondary);
  font-size: 13px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
}

.content {
  flex: 1;
  padding: 20px;
  overflow: auto;
}
</style>
