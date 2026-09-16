import http from './client'
import type { SandboxPolicyCreate, SandboxPolicyDetail, SandboxPolicySummary } from '@/types'

/** 沙箱策略接口（对应后端 /api/v1/sandbox）。 */
export const sandboxApi = {
  list(): Promise<SandboxPolicySummary[]> {
    return http.get('/v1/sandbox').then((r) => r.data)
  },
  get(id: string): Promise<SandboxPolicyDetail> {
    return http.get(`/v1/sandbox/${id}`).then((r) => r.data)
  },
  create(payload: SandboxPolicyCreate): Promise<SandboxPolicyDetail> {
    return http.post('/v1/sandbox', payload).then((r) => r.data)
  },
  update(id: string, payload: SandboxPolicyCreate): Promise<SandboxPolicyDetail> {
    return http.put(`/v1/sandbox/${id}`, payload).then((r) => r.data)
  },
}
