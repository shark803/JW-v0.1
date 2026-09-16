import http from './client'
import type { WorkbenchAskRequest, WorkbenchAskResponse } from '@/types'

/** 开发者工作台接口（对应后端 /api/v1/workbench）。 */
export const workbenchApi = {
  ask(payload: WorkbenchAskRequest): Promise<WorkbenchAskResponse> {
    return http.post('/v1/workbench/ask', payload).then((r) => r.data)
  },
}
