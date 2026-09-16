<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { setToken } from '@/utils/authToken'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const form = reactive({ username: '', password: '' })
const loading = ref(false)

async function submit() {
  if (!form.username || !form.password) {
    ElMessage.warning('请输入用户名与密码')
    return
  }
  loading.value = true
  try {
    await auth.login({ username: form.username, password: form.password })
    ElMessage.success(`欢迎，${auth.user?.displayName ?? form.username}`)
    const redirect = (route.query.redirect as string) || '/home'
    router.replace(redirect)
  } catch {
    ElMessage.error('登录失败：用户名或密码错误')
  } finally {
    loading.value = false
  }
}

function ssoLogin() {
  // 跳转到后端 OIDC 授权入口（后端 307 重定向到 IdP）
  const base = import.meta.env.VITE_API_BASE_URL ?? '/api'
  window.location.href = `${base}/v1/auth/oidc/authorize`
}

// SSO 回调会带 ?token= 跳回本页：存令牌、拉用户、进首页
onMounted(async () => {
  const token = route.query.token as string | undefined
  if (token) {
    setToken(token)
    await auth.fetchMe()
    if (auth.isAuthenticated) {
      ElMessage.success(`欢迎，${auth.user?.displayName ?? ''}`)
      router.replace('/home')
    }
  }
})
</script>

<template>
  <div class="login">
    <div class="login__card">
      <div class="login__brand">精卫 FDE平台</div>
      <p class="login__sub">企业内网 AI Coding 管理与协作平台</p>
      <el-form label-position="top" @keyup.enter="submit">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="如 admin / zhangsan / lisi" size="large" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="密码" size="large" />
        </el-form-item>
        <el-button type="primary" size="large" :loading="loading" style="width: 100%" @click="submit">
          登录
        </el-button>
      </el-form>
      <el-divider>或</el-divider>
      <el-button size="large" style="width: 100%" @click="ssoLogin">使用 SSO 登录</el-button>
      <p class="login__hint">演示账号：admin / admin123（密码均为用户名+123）</p>
    </div>
  </div>
</template>

<style scoped>
.login {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-bg);
}
.login__card {
  width: 360px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-md);
  padding: 32px 28px;
}
.login__brand {
  font-size: 22px;
  font-weight: 700;
  color: var(--color-primary);
}
.login__sub {
  margin: 6px 0 22px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.login__hint {
  margin: 16px 0 0;
  color: var(--color-text-tertiary);
  font-size: 12px;
  text-align: center;
}
</style>
