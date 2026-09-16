import http from './client'
import type { SystemSettings } from '@/types'

export interface CodePlatformTestResult {
  ok: boolean
  baseUrl: string
  version: string
  user: string
}

export interface ModelGatewayTestResult {
  ok: boolean
  baseUrl: string
  protocol: string
  model: string
  reply: string
}

export interface CodePlatformRepo {
  name: string
  namespace: string
  pathWithNamespace: string
  defaultBranch: string
  httpUrl: string
  visibility: string
  permission: string
}

/** 系统设置接口（对应后端 /api/v1/settings）。 */
export const settingsApi = {
  get(): Promise<SystemSettings> {
    return http.get('/v1/settings').then((r) => r.data)
  },
  update(payload: SystemSettings): Promise<SystemSettings> {
    return http.put('/v1/settings', payload).then((r) => r.data)
  },
  testCodePlatform(): Promise<CodePlatformTestResult> {
    return http.post('/v1/settings/code-platform/test').then((r) => r.data)
  },
  testModelGateway(): Promise<ModelGatewayTestResult> {
    return http.post('/v1/settings/model-gateway/test').then((r) => r.data)
  },
  listCodePlatformRepos(search = ''): Promise<CodePlatformRepo[]> {
    return http.get('/v1/settings/code-platform/repos', { params: { search } }).then((r) => r.data)
  },
}
