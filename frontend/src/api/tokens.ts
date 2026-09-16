import http from './client'
import type { AccessToken, AccessTokenCreate, AccessTokenCreated } from '@/types'

/** 访问令牌接口（对应后端 /api/v1/tokens）。 */
export const tokenApi = {
  list(): Promise<AccessToken[]> {
    return http.get('/v1/tokens').then((r) => r.data)
  },
  create(payload: AccessTokenCreate): Promise<AccessTokenCreated> {
    return http.post('/v1/tokens', payload).then((r) => r.data)
  },
  revoke(id: string): Promise<void> {
    return http.delete(`/v1/tokens/${id}`).then(() => undefined)
  },
}
