import http from './client'
import type { User, UserCreate, UserUpdate } from '@/types'

/** 用户管理接口（对应后端 /api/v1/users，仅系统管理员）。 */
export const userApi = {
  list(): Promise<User[]> {
    return http.get('/v1/users').then((r) => r.data)
  },
  create(payload: UserCreate): Promise<User> {
    return http.post('/v1/users', payload).then((r) => r.data)
  },
  update(id: string, payload: UserUpdate): Promise<User> {
    return http.put(`/v1/users/${id}`, payload).then((r) => r.data)
  },
  resetPassword(id: string, password: string): Promise<void> {
    return http.post(`/v1/users/${id}/password`, { password }).then(() => undefined)
  },
  remove(id: string): Promise<void> {
    return http.delete(`/v1/users/${id}`).then(() => undefined)
  },
}
