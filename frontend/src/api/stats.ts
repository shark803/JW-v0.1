import http from './client'
import type { MetricsResponse, OverviewResponse } from '@/types'

/** 统计 / 首页概览接口（对应后端 /api/v1/stats）。 */
export const statsApi = {
  overview(): Promise<OverviewResponse> {
    return http.get('/v1/stats/overview').then((r) => r.data)
  },
  metrics(): Promise<MetricsResponse> {
    return http.get('/v1/stats/metrics').then((r) => r.data)
  },
}
