import http from './client'
import type {
  AgentTaskCreate,
  AgentTaskDetail,
  AgentTaskSummary,
  OpenCodeSyncedSession,
  RepoCommit,
  TaskGitLabState,
} from '@/types'

/** 任务列表筛选参数（对应后端查询参数）。 */
export interface TaskListParams {
  projectId?: string
  status?: string
  mode?: string
  q?: string
  pendingOnly?: boolean
}

/** Agent 任务接口（对应后端 /api/v1/tasks）。 */
export const taskApi = {
  list(params?: TaskListParams): Promise<AgentTaskSummary[]> {
    return http.get('/v1/tasks', { params }).then((r) => r.data)
  },
  get(id: string): Promise<AgentTaskDetail> {
    return http.get(`/v1/tasks/${id}`).then((r) => r.data)
  },
  create(payload: AgentTaskCreate): Promise<AgentTaskDetail> {
    return http.post('/v1/tasks', payload).then((r) => r.data)
  },
  approvePlan(id: string): Promise<AgentTaskDetail> {
    return http.post(`/v1/tasks/${id}/plan/approve`).then((r) => r.data)
  },
  rejectPlan(id: string): Promise<AgentTaskDetail> {
    return http.post(`/v1/tasks/${id}/plan/reject`).then((r) => r.data)
  },
  createPr(id: string): Promise<AgentTaskDetail> {
    return http.post(`/v1/tasks/${id}/pr`).then((r) => r.data)
  },
  commits(id: string): Promise<RepoCommit[]> {
    return http.get(`/v1/tasks/${id}/commits`).then((r) => r.data)
  },
  /** 实时 GitLab 状态（MR/流水线/Diff/ahead-behind），协调模式据此镜像。 */
  gitlabState(id: string): Promise<TaskGitLabState> {
    return http.get(`/v1/tasks/${id}/gitlab-state`).then((r) => r.data)
  },
  /** 结构化关联到本任务的 OpenCode/Pi 会话。 */
  sessions(id: string): Promise<OpenCodeSyncedSession[]> {
    return http.get(`/v1/tasks/${id}/sessions`).then((r) => r.data)
  },
  execute(id: string): Promise<AgentTaskDetail> {
    return http.post(`/v1/tasks/${id}/execute`).then((r) => r.data)
  },
  applyBranch(id: string): Promise<AgentTaskDetail> {
    return http.post(`/v1/tasks/${id}/apply`).then((r) => r.data)
  },
  /** 下载 Patch：取回文本并触发浏览器下载。 */
  async downloadPatch(id: string): Promise<void> {
    const resp = await http.get(`/v1/tasks/${id}/patch`, { responseType: 'blob' })
    const url = URL.createObjectURL(resp.data as Blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `task_${id}.patch`
    a.click()
    URL.revokeObjectURL(url)
  },
}


