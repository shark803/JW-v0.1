<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { sandboxApi } from '@/api/sandbox'
import type { SandboxMode, SandboxPolicyCreate, SandboxPolicySummary } from '@/types'

const loading = ref(false)
const saving = ref(false)
const policies = ref<SandboxPolicySummary[]>([])
const selectedId = ref<string | null>(null)

const modeOptions: { label: string; value: SandboxMode; hint?: string }[] = [
  { label: '轻量容器沙箱', value: 'light_container', hint: 'MVP 默认' },
  { label: 'AIO Sandbox（all-in-one）', value: 'aio_sandbox', hint: '独立 AIO 容器执行，内置 Python/Node/Jupyter' },
  { label: '本机隔离工作区', value: 'local_isolated', hint: '隔离弱，慎用' },
  { label: 'Kubernetes Job', value: 'k8s_job', hint: '后续增强' },
  { label: '微虚拟机', value: 'micro_vm', hint: '高安全场景' },
]

function emptyForm(): SandboxPolicyCreate {
  return {
    name: '',
    mode: 'light_container',
    network: { publicAccess: false, allowInternalHosts: ['git.local', 'nexus.local'] },
    filesystem: { repoReadonly: true, workspaceWritable: true },
    resources: { cpu: 4, memoryGb: 8, diskGb: 20, timeoutMinutes: 30 },
    approval: {
      plan: true,
      nonWhitelistCommand: true,
      largeChange: true,
      createPr: true,
      maxChangedFiles: 10,
    },
    commandWhitelist: ['git', 'rg', 'find'],
  }
}
const form = reactive<SandboxPolicyCreate>(emptyForm())

async function load() {
  loading.value = true
  try {
    policies.value = await sandboxApi.list()
    if (!selectedId.value && policies.value.length) await select(policies.value[0].id)
  } catch {
    ElMessage.error('加载沙箱策略失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

async function select(id: string) {
  try {
    const d = await sandboxApi.get(id)
    selectedId.value = id
    Object.assign(form, {
      name: d.name,
      mode: d.mode,
      network: { ...d.network, allowInternalHosts: [...d.network.allowInternalHosts] },
      filesystem: { ...d.filesystem },
      resources: { ...d.resources },
      approval: { ...d.approval },
      commandWhitelist: [...d.commandWhitelist],
    })
  } catch {
    ElMessage.error('加载策略详情失败')
  }
}

function createNew() {
  selectedId.value = null
  Object.assign(form, emptyForm())
}

async function save() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写策略名称')
    return
  }
  saving.value = true
  try {
    const saved = selectedId.value
      ? await sandboxApi.update(selectedId.value, { ...form })
      : await sandboxApi.create({ ...form })
    selectedId.value = saved.id
    ElMessage.success(selectedId.value ? '策略已保存' : '策略已创建')
    await load()
  } catch {
    ElMessage.error('保存失败，请确认后端服务可用')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="sb">
    <header class="sb__header">
      <div>
        <h1 class="sb__title">沙箱策略</h1>
      </div>
      <el-button type="primary" @click="createNew">新建策略</el-button>
    </header>

    <div class="sb__body">
      <!-- 左：策略列表 -->
      <aside class="sb__list" v-loading="loading">
        <button
          v-for="p in policies"
          :key="p.id"
          class="policy"
          :class="{ 'policy--active': selectedId === p.id }"
          @click="select(p.id)"
        >
          <div class="policy__name">{{ p.name }}</div>
          <div class="policy__meta">
            <el-tag size="small" effect="plain">{{ p.commandCount }} 命令</el-tag>
            <el-tag size="small" :type="p.publicAccess ? 'danger' : 'success'" effect="plain">
              {{ p.publicAccess ? '允许公网' : '禁公网' }}
            </el-tag>
            <span class="policy__used">{{ p.usedByProjects }} 项目</span>
          </div>
        </button>
        <el-empty v-if="!loading && !policies.length" :image-size="60" description="暂无策略" />
      </aside>

      <!-- 右：编辑表单 -->
      <div class="sb__edit">
        <el-form label-width="120px" label-position="right">
          <el-form-item label="策略名称" required>
            <el-input v-model="form.name" style="max-width: 320px" />
          </el-form-item>

          <el-form-item label="沙箱模式">
            <el-radio-group v-model="form.mode">
              <el-radio v-for="m in modeOptions" :key="m.value" :value="m.value">
                {{ m.label }}<span v-if="m.hint" class="opt-hint">（{{ m.hint }}）</span>
              </el-radio>
            </el-radio-group>
          </el-form-item>

          <el-divider content-position="left">文件系统</el-divider>
          <el-form-item label="仓库只读">
            <el-switch v-model="form.filesystem.repoReadonly" />
            <span class="hint">所有变更通过 overlay 工作层产生</span>
          </el-form-item>
          <el-form-item label="工作区可写">
            <el-switch v-model="form.filesystem.workspaceWritable" />
          </el-form-item>

          <el-divider content-position="left">网络策略</el-divider>
          <el-form-item label="允许公网">
            <el-switch v-model="form.network.publicAccess" />
            <span class="hint">内网场景默认禁止公网访问</span>
          </el-form-item>
          <el-form-item label="内网白名单">
            <el-select
              v-model="form.network.allowInternalHosts"
              multiple
              filterable
              allow-create
              default-first-option
              style="width: 100%; max-width: 480px"
              placeholder="如 git.local、nexus.local"
            />
          </el-form-item>

          <el-divider content-position="left">命令白名单</el-divider>
          <el-form-item label="允许命令">
            <el-select
              v-model="form.commandWhitelist"
              multiple
              filterable
              allow-create
              default-first-option
              style="width: 100%; max-width: 600px"
              placeholder="非白名单命令默认阻断"
            />
          </el-form-item>

          <el-divider content-position="left">资源限制</el-divider>
          <el-form-item label="资源">
            <div class="resources">
              <span>CPU</span>
              <el-input-number v-model="form.resources.cpu" :min="1" :max="32" size="small" />
              <span>内存(GB)</span>
              <el-input-number v-model="form.resources.memoryGb" :min="1" :max="128" size="small" />
              <span>磁盘(GB)</span>
              <el-input-number v-model="form.resources.diskGb" :min="5" :max="500" size="small" />
              <span>超时(分)</span>
              <el-input-number v-model="form.resources.timeoutMinutes" :min="5" :max="240" size="small" />
            </div>
          </el-form-item>

          <el-divider content-position="left">人工确认</el-divider>
          <el-form-item label="确认项">
            <div class="approvals">
              <el-checkbox v-model="form.approval.plan">执行前展示计划</el-checkbox>
              <el-checkbox v-model="form.approval.nonWhitelistCommand">执行非白名单命令</el-checkbox>
              <el-checkbox v-model="form.approval.largeChange">大范围修改</el-checkbox>
              <el-checkbox v-model="form.approval.createPr">创建 PR 前</el-checkbox>
            </div>
          </el-form-item>
          <el-form-item label="修改文件阈值">
            <el-input-number v-model="form.approval.maxChangedFiles" :min="1" :max="200" />
            <span class="hint">超过该文件数需要确认</span>
          </el-form-item>

          <el-form-item>
            <el-button type="primary" :loading="saving" @click="save">
              {{ selectedId ? '保存策略' : '创建策略' }}
            </el-button>
            <span v-if="selectedId" class="editing-id">编辑中：{{ selectedId }}</span>
          </el-form-item>
        </el-form>
      </div>
    </div>
  </section>
</template>

<style scoped>
.sb__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
}
.sb__title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}
.sb__desc {
  margin: 4px 0 0;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.sb__body {
  display: flex;
  gap: 16px;
  align-items: flex-start;
}
.sb__list {
  width: 260px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.policy {
  text-align: left;
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  border-radius: var(--radius-md);
  padding: 12px 14px;
  cursor: pointer;
}
.policy:hover {
  border-color: var(--color-primary-light-5, #92b1f5);
}
.policy--active {
  border-color: var(--color-primary);
  background: var(--color-primary-soft);
}
.policy__name {
  font-weight: 600;
  color: var(--color-text);
  margin-bottom: 6px;
}
.policy__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.policy__used {
  color: var(--color-text-tertiary);
  font-size: 12px;
}
.sb__edit {
  flex: 1;
  min-width: 0;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 24px 24px 8px;
}
.hint {
  margin-left: 10px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}
.opt-hint {
  color: var(--color-text-tertiary);
  font-size: 12px;
}
.resources {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.approvals {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 20px;
}
.editing-id {
  margin-left: 12px;
  color: var(--color-text-tertiary);
  font-size: 12px;
  font-family: var(--font-mono);
}
</style>
