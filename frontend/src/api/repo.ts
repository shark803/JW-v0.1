import http from './client'
import type { RepoCommit, RepoCommitResult, RepoFile, RepoNode } from '@/types'

/** 仓库文件读写接口（对应后端 /api/v1/projects/{id}/repo，走真实 GitLab）。 */
export const repoApi = {
  tree(projectId: string, ref: string, path = ''): Promise<RepoNode[]> {
    return http.get(`/v1/projects/${projectId}/repo/tree`, { params: { ref, path } }).then((r) => r.data)
  },
  file(projectId: string, path: string, ref: string): Promise<RepoFile> {
    return http.get(`/v1/projects/${projectId}/repo/file`, { params: { path, ref } }).then((r) => r.data)
  },
  commit(
    projectId: string,
    payload: { path: string; content: string; message?: string; branch?: string; baseBranch?: string },
  ): Promise<RepoCommitResult> {
    return http.post(`/v1/projects/${projectId}/repo/commit`, payload).then((r) => r.data)
  },
  branches(projectId: string): Promise<{ name: string; default: boolean; commit: string }[]> {
    return http.get(`/v1/projects/${projectId}/branches`).then((r) => r.data)
  },
  commits(projectId: string, ref = '', limit = 20): Promise<RepoCommit[]> {
    return http.get(`/v1/projects/${projectId}/repo/commits`, { params: { ref, limit } }).then((r) => r.data)
  },
}
