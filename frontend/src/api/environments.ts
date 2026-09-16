import http from './client'
import type {
  BuildEnvironmentCreate,
  BuildEnvironmentDetail,
  BuildEnvironmentSummary,
} from '@/types'

/** 环境包中心接口（对应后端 /api/v1/environments）。 */
export const environmentApi = {
  list(): Promise<BuildEnvironmentSummary[]> {
    return http.get('/v1/environments').then((r) => r.data)
  },
  get(id: string): Promise<BuildEnvironmentDetail> {
    return http.get(`/v1/environments/${id}`).then((r) => r.data)
  },
  register(payload: BuildEnvironmentCreate): Promise<BuildEnvironmentDetail> {
    return http.post('/v1/environments', payload).then((r) => r.data)
  },
  verify(id: string): Promise<BuildEnvironmentDetail> {
    return http.post(`/v1/environments/${id}/verify`).then((r) => r.data)
  },
}
