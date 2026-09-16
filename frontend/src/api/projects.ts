import http from './client'
import type { Project, ProjectStatus } from '@/types'

/** 新建项目提交载荷（对应后端 ProjectCreate，字段为 camelCase）。 */
export interface ProjectCreatePayload {
  name: string
  key?: string
  repoUrl: string
  defaultBranch: string
  owner: string
  team?: string
  enableMode: 'enabled' | 'gray' | 'disabled'
  language?: string
  skillIds?: string[]
}

/** 更新项目配置载荷（对应后端 ProjectUpdate，全部可选）。 */
export interface ProjectUpdatePayload {
  name?: string
  owner?: string
  team?: string
  defaultBranch?: string
  status?: ProjectStatus
  environmentId?: string | null
  sandboxPolicyId?: string | null
  skillIds?: string[]
}

/** 项目分支（真实调用 GitLab）。 */
export interface ProjectBranch {
  name: string
  default: boolean
  commit: string
}

/** 项目相关接口（对应后端 /api/v1/projects） */
export const projectApi = {
  list(): Promise<Project[]> {
    return http.get('/v1/projects').then((r) => r.data)
  },
  get(id: string): Promise<Project> {
    return http.get(`/v1/projects/${id}`).then((r) => r.data)
  },
  create(payload: ProjectCreatePayload): Promise<Project> {
    return http.post('/v1/projects', payload).then((r) => r.data)
  },
  update(id: string, payload: ProjectUpdatePayload): Promise<Project> {
    return http.put(`/v1/projects/${id}`, payload).then((r) => r.data)
  },
  branches(id: string): Promise<ProjectBranch[]> {
    return http.get(`/v1/projects/${id}/branches`).then((r) => r.data)
  },
  remove(id: string): Promise<void> {
    return http.delete(`/v1/projects/${id}`).then(() => undefined)
  },
}

