import axios, { type AxiosInstance } from 'axios'
import http from './client'
import type {
  OpenCodeLogItem,
  OpenCodeSession,
  OpenCodeSyncedSession,
  OpenCodeSyncedSessionDetail,
  OpenCodeWorkspace,
} from '@/types'

/**
 * OpenCode 工作区客户端（M1 · client-side 联动）。
 *
 * - buildWorkspace：调平台后端生成受治理配置（走统一 client.ts，带平台鉴权）。
 * - 其余方法：直连开发者**本机** opencode serve（localhost），不经平台后端代理，
 *   保持低延迟与真 IDE 语义；平台仅通过 OpenCode 侧挂载的 MCP + 网关治理/审计。
 */

const DEFAULT_SERVE = 'http://127.0.0.1:4599'
let serveBase = DEFAULT_SERVE
let oc: AxiosInstance = axios.create({ baseURL: serveBase, timeout: 180_000 })

export function setServeUrl(url: string): void {
  serveBase = url.replace(/\/+$/, '')
  oc = axios.create({ baseURL: serveBase, timeout: 180_000 })
}

export function getServeUrl(): string {
  return serveBase
}

export const opencodeApi = {
  /** 平台侧：生成受治理 opencode.jsonc + 启动命令 + 一次性 PAT。 */
  buildWorkspace(projectId: string): Promise<OpenCodeWorkspace> {
    return http.post('/v1/workbench/opencode/config', { projectId }).then((r) => r.data)
  },

  /** 本机 serve：健康检查。 */
  health(): Promise<{ healthy: boolean }> {
    return oc.get('/api/health').then((r) => r.data)
  },

  /** 本机 serve：会话列表（含 VSCode 插件建的会话 → 体现同步）。 */
  listSessions(): Promise<OpenCodeSession[]> {
    return oc.get('/api/session').then((r) => r.data?.data ?? [])
  },

  /** 本机 serve：新建会话。 */
  createSession(title?: string): Promise<OpenCodeSession> {
    return oc.post('/api/session', title ? { title } : {}).then((r) => r.data?.data)
  },

  /** 本机 serve：会话消息日志（扁平 typed 列表）。 */
  messages(sessionId: string): Promise<OpenCodeLogItem[]> {
    return oc.get(`/api/session/${sessionId}/message`).then((r) => r.data?.data ?? [])
  },

  /** 本机 serve：发送 prompt（异步，回复经后续轮询 messages 获取）。 */
  prompt(sessionId: string, text: string): Promise<void> {
    return oc
      .post(`/api/session/${sessionId}/prompt`, { prompt: { text } })
      .then(() => undefined)
  },

  /** 平台侧：已同步的跨入口会话列表（集中管理视图）。 */
  syncedSessions(params?: { projectId?: string; source?: string }): Promise<OpenCodeSyncedSession[]> {
    return http.get('/v1/opencode/sessions', { params }).then((r) => r.data)
  },

  /** 平台侧：已同步会话详情（含镜像消息）。 */
  syncedSessionDetail(id: string): Promise<OpenCodeSyncedSessionDetail> {
    return http.get(`/v1/opencode/sessions/${id}`).then((r) => r.data)
  },
}
