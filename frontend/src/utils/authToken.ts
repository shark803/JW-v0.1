/** 会话令牌存取（localStorage）。独立模块，避免 client ↔ store 循环依赖。 */
const KEY = 'jw_token'

export function getToken(): string {
  return localStorage.getItem(KEY) ?? ''
}

export function setToken(token: string): void {
  localStorage.setItem(KEY, token)
}

export function clearToken(): void {
  localStorage.removeItem(KEY)
}
