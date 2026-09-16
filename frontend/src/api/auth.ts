import http from './client'
import type { LoginRequest, LoginResponse, User } from '@/types'

/** 认证接口（对应后端 /api/v1/auth）。 */
export const authApi = {
  login(payload: LoginRequest): Promise<LoginResponse> {
    return http.post('/v1/auth/login', payload).then((r) => r.data)
  },
  me(): Promise<User> {
    return http.get('/v1/auth/me').then((r) => r.data)
  },
  logout(): Promise<void> {
    return http.post('/v1/auth/logout').then(() => undefined)
  },
}
