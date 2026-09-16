import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import MainLayout from '@/layouts/MainLayout.vue'
import { useAuthStore } from '@/stores/auth'

/**
 * 路由按 PRD「一级导航」组织。
 * 每个一级菜单对应 views/ 下的一个目录，使用懒加载。
 */
const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/auth/LoginView.vue'),
    meta: { title: '登录', public: true },
  },
  {
    path: '/',
    component: MainLayout,
    redirect: '/home',
    children: [
      {
        path: 'home',
        name: 'home',
        component: () => import('@/views/home/HomeView.vue'),
        meta: { title: '首页' },
      },
      {
        path: 'projects',
        name: 'projects',
        component: () => import('@/views/projects/ProjectListView.vue'),
        meta: { title: '项目' },
      },
      {
        path: 'projects/new',
        name: 'project-create',
        component: () => import('@/views/projects/ProjectCreateWizard.vue'),
        meta: { title: '新建项目' },
      },
      {
        path: 'projects/:id',
        name: 'project-detail',
        component: () => import('@/views/projects/ProjectDetailView.vue'),
        meta: { title: '项目详情' },
      },
      {
        path: 'projects/:id/config',
        name: 'project-config',
        component: () => import('@/views/projects/ProjectConfigView.vue'),
        meta: { title: '项目配置' },
      },
      {
        path: 'tasks',
        name: 'tasks',
        component: () => import('@/views/tasks/TaskListView.vue'),
        meta: { title: 'AI 任务' },
      },
      {
        path: 'tasks/:id',
        name: 'task-detail',
        component: () => import('@/views/tasks/TaskDetailView.vue'),
        meta: { title: '任务详情' },
      },
      {
        path: 'workbench',
        name: 'workbench',
        component: () => import('@/views/workbench/WorkbenchView.vue'),
        meta: { title: '开发者工作台' },
      },
      {
        path: 'environments',
        name: 'environments',
        component: () => import('@/views/environments/EnvironmentListView.vue'),
        meta: { title: '环境包' },
      },
      {
        path: 'sandbox',
        name: 'sandbox',
        component: () => import('@/views/sandbox/SandboxPolicyView.vue'),
        meta: { title: '沙箱策略' },
      },
      {
        path: 'knowledge',
        name: 'knowledge',
        component: () => import('@/views/knowledge/KnowledgeView.vue'),
        meta: { title: '知识库联动' },
      },
      {
        path: 'skills',
        name: 'skills',
        component: () => import('@/views/skills/SkillListView.vue'),
        meta: { title: 'Skills' },
      },
      {
        path: 'audit',
        name: 'audit',
        component: () => import('@/views/audit/AuditView.vue'),
        meta: { title: '审计' },
      },
      {
        path: 'stats',
        name: 'stats',
        component: () => import('@/views/stats/StatsView.vue'),
        meta: { title: '统计' },
      },
      {
        path: 'settings',
        name: 'settings',
        component: () => import('@/views/settings/SettingsView.vue'),
        meta: { title: '系统设置' },
      },
      {
        path: 'integrations',
        name: 'integrations',
        component: () => import('@/views/integrations/IntegrationsView.vue'),
        meta: { title: '集成接入' },
      },
      {
        path: 'users',
        name: 'users',
        component: () => import('@/views/users/UserManageView.vue'),
        meta: { title: '用户管理' },
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 全站强制登录：未登录访问非 public 路由 → 跳登录页（带 redirect）。
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.ready) await auth.fetchMe()
  if (to.meta.public) {
    if (to.name === 'login' && auth.isAuthenticated) return { path: '/home' }
    return true
  }
  if (!auth.isAuthenticated) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  return true
})

router.afterEach((to) => {
  const base = import.meta.env.VITE_APP_TITLE ?? '精卫 FDE平台'
  document.title = to.meta.title ? `${to.meta.title as string} · ${base}` : base
})

export default router
