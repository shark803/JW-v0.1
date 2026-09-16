import http from './client'
import type { AuditPage, RiskLevel } from '@/types'

export interface AuditFilter {
  project?: string
  risk?: RiskLevel
  source?: string
  keyword?: string
}

/** 审计接口（对应后端 /api/v1/audit）。 */
export const auditApi = {
  events(filter: AuditFilter = {}): Promise<AuditPage> {
    const params: Record<string, string> = {}
    if (filter.project) params.project = filter.project
    if (filter.risk) params.risk = filter.risk
    if (filter.source) params.source = filter.source
    if (filter.keyword) params.keyword = filter.keyword
    return http.get('/v1/audit/events', { params }).then((r) => r.data)
  },
}
