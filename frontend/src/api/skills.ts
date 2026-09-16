import http from './client'
import type { SkillDetail, SkillImport, SkillSummary } from '@/types'

/** Skills 中心接口（对应后端 /api/v1/skills）。 */
export const skillApi = {
  list(): Promise<SkillSummary[]> {
    return http.get('/v1/skills').then((r) => r.data)
  },
  get(id: string): Promise<SkillDetail> {
    return http.get(`/v1/skills/${id}`).then((r) => r.data)
  },
  import(payload: SkillImport): Promise<SkillDetail> {
    return http.post('/v1/skills', payload).then((r) => r.data)
  },
  publish(id: string): Promise<SkillDetail> {
    return http.post(`/v1/skills/${id}/publish`).then((r) => r.data)
  },
  deprecate(id: string): Promise<SkillDetail> {
    return http.post(`/v1/skills/${id}/deprecate`).then((r) => r.data)
  },
}
