import http from './client'
import type { PiWorkspace } from '@/types'

/** Pi Coding Agent 工作区配置（对应后端 /api/v1/workbench/pi/config）。 */
export const piApi = {
  buildWorkspace(projectId: string): Promise<PiWorkspace> {
    return http.post('/v1/workbench/pi/config', { projectId }).then((r) => r.data)
  },
}
