import axios, { type AxiosInstance } from 'axios'
import { clearToken, getToken } from '@/utils/authToken'

/**
 * 统一 HTTP 客户端。
 * - baseURL 取自环境变量，开发模式经 Vite 代理转发到 FastAPI。
 * - 请求拦截器注入会话令牌（Bearer）；响应 401 时清令牌并跳登录页。
 */
const http: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api',
  timeout: 30_000,
})

http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status
    const url: string = error?.config?.url ?? ''
    // 登录接口自身的 401 交给页面处理；其余 401 视为会话失效
    if (status === 401 && !url.includes('/auth/login')) {
      clearToken()
      if (!window.location.pathname.startsWith('/login')) {
        window.location.assign('/login')
      }
    }
    return Promise.reject(error)
  },
)

export default http
