import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { authApi } from '@/api/auth'
import type { LoginRequest, User } from '@/types'
import { clearToken, getToken, setToken } from '@/utils/authToken'

/**
 * 鉴权状态：本地用户名/密码登录，会话令牌持久化于 localStorage。
 * 角色用于侧栏菜单可见性（PRD §3 / §5.2）。
 */
export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const ready = ref(false) // 是否已尝试过 fetchMe
  // 令牌以响应式 ref 持有：localStorage 本身非响应式，若在计算属性里直接读 getToken()，
  // 未登录时 `!!getToken()` 为 false 会短路、导致 user 依赖未被追踪，登录后计算属性不刷新，
  // 表现为「登录成功却不跳转，刷新后才跳」。故用 token.value 参与计算并在各处同步。
  const token = ref(getToken())

  const isAuthenticated = computed(() => !!token.value && !!user.value)
  const role = computed(() => user.value?.role ?? null)

  async function login(payload: LoginRequest): Promise<void> {
    const resp = await authApi.login(payload)
    setToken(resp.token)
    token.value = resp.token
    user.value = resp.user
    ready.value = true
  }

  async function fetchMe(): Promise<void> {
    token.value = getToken() // 同步外部写入的令牌（如 SSO 回调 setToken）
    if (!token.value) {
      user.value = null
      ready.value = true
      return
    }
    try {
      user.value = await authApi.me()
    } catch {
      user.value = null
      clearToken()
      token.value = ''
    } finally {
      ready.value = true
    }
  }

  async function logout(): Promise<void> {
    try {
      await authApi.logout()
    } catch {
      // 即使后端失败也清本地
    }
    clearToken()
    token.value = ''
    user.value = null
  }

  return { user, role, ready, isAuthenticated, login, fetchMe, logout }
})
