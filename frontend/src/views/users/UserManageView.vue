<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { userApi } from '@/api/users'
import type { Role, User, UserCreate } from '@/types'

const loading = ref(false)
const users = ref<User[]>([])

const roleOptions: { label: string; value: Role }[] = [
  { label: '系统管理员', value: 'system_admin' },
  { label: '项目管理员', value: 'project_admin' },
  { label: '开发者', value: 'developer' },
  { label: 'Reviewer', value: 'reviewer' },
  { label: '审计员', value: 'auditor' },
  { label: '只读用户', value: 'viewer' },
]

const dialog = ref(false)
const submitting = ref(false)
const form = reactive<UserCreate>({ username: '', displayName: '', role: 'developer', password: '' })

async function load() {
  loading.value = true
  try {
    users.value = await userApi.list()
  } catch {
    ElMessage.error('加载用户失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, { username: '', displayName: '', role: 'developer', password: '' })
  dialog.value = true
}

async function submitCreate() {
  if (!form.username || !form.displayName || !form.password) {
    ElMessage.warning('请填写用户名、显示名与密码')
    return
  }
  submitting.value = true
  try {
    await userApi.create({ ...form })
    ElMessage.success('用户已创建')
    dialog.value = false
    await load()
  } catch (e: unknown) {
    const status = (e as { response?: { status?: number } })?.response?.status
    ElMessage.error(status === 409 ? '用户名已存在' : '创建失败')
  } finally {
    submitting.value = false
  }
}

async function changeRole(u: User, role: Role) {
  try {
    await userApi.update(u.id, { role })
    ElMessage.success('角色已更新')
    await load()
  } catch {
    ElMessage.error('更新失败')
  }
}

async function toggleDisabled(u: User) {
  try {
    await userApi.update(u.id, { disabled: !u.disabled })
    ElMessage.success(u.disabled ? '已启用' : '已停用')
    await load()
  } catch {
    ElMessage.error('操作失败')
  }
}

async function resetPwd(u: User) {
  try {
    const { value } = await ElMessageBox.prompt(`为「${u.displayName}」设置新密码`, '重置密码', {
      inputType: 'password',
      inputPlaceholder: '至少 6 位',
    })
    if (!value || value.length < 6) {
      ElMessage.warning('密码至少 6 位')
      return
    }
    await userApi.resetPassword(u.id, value)
    ElMessage.success('密码已重置')
  } catch {
    /* 取消 */
  }
}

async function remove(u: User) {
  try {
    await ElMessageBox.confirm(`确认删除用户「${u.displayName}」？`, '删除用户', { type: 'warning' })
  } catch {
    return
  }
  try {
    await userApi.remove(u.id)
    ElMessage.info('已删除')
    await load()
  } catch {
    ElMessage.error('删除失败')
  }
}

onMounted(load)
</script>

<template>
  <section class="page">
    <header class="page__header">
      <h1 class="page__title">用户管理</h1>
      <el-button type="primary" @click="openCreate">新建用户</el-button>
    </header>

    <el-table v-loading="loading" :data="users" stripe style="width: 100%">
      <el-table-column prop="username" label="用户名" min-width="140" />
      <el-table-column prop="displayName" label="显示名" min-width="180" />
      <el-table-column label="角色" width="180">
        <template #default="{ row }">
          <el-select
            :model-value="row.role"
            size="small"
            style="width: 140px"
            @change="(v: Role) => changeRole(row as User, v)"
          >
            <el-option v-for="r in roleOptions" :key="r.value" :label="r.label" :value="r.value" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.disabled ? 'danger' : 'success'" size="small" effect="plain">
            {{ row.disabled ? '已停用' : '正常' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="resetPwd(row as User)">重置密码</el-button>
          <el-button link type="warning" size="small" @click="toggleDisabled(row as User)">
            {{ row.disabled ? '启用' : '停用' }}
          </el-button>
          <el-button link type="danger" size="small" @click="remove(row as User)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" title="新建用户" width="460px">
      <el-form label-width="80px" label-position="right">
        <el-form-item label="用户名" required>
          <el-input v-model="form.username" placeholder="登录用用户名" />
        </el-form-item>
        <el-form-item label="显示名" required>
          <el-input v-model="form.displayName" placeholder="如 张三" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="form.role" style="width: 100%">
            <el-option v-for="r in roleOptions" :key="r.value" :label="r.label" :value="r.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="密码" required>
          <el-input v-model="form.password" type="password" show-password placeholder="初始密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitCreate">创建</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.page__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
}
.page__title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}
</style>
