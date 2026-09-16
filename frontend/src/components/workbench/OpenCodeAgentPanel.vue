<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getServeUrl, opencodeApi, setServeUrl } from '@/api/opencode'
import type {
  OpenCodeLogItem,
  OpenCodeSession,
  OpenCodeSyncedSession,
  OpenCodeSyncedSessionDetail,
  OpenCodeWorkspace,
} from '@/types'

/**
 * OpenCode Agent 面板（嵌入统一开发工作区右栏）。
 * client-side：连接开发者本机 opencode serve，会话直接驱动本机 checkout；
 * 平台侧仅生成受治理配置 + 集中会话同步观测。绑定任务时对提交软性打 JW-Task 标记。
 */
const props = defineProps<{ projectId: string; taskId?: string }>()

interface Bubble {
  role: 'user' | 'assistant'
  text: string
  tools: string[]
}

// 配置生成（折叠）
const ws = ref<OpenCodeWorkspace | null>(null)
const building = ref(false)
const configText = computed(() => (ws.value ? JSON.stringify(ws.value.config, null, 2) : ''))

// 连接本机 serve
const serveUrl = ref(getServeUrl())
const connected = ref(false)
const connecting = ref(false)
const sessions = ref<OpenCodeSession[]>([])

// 会话与对话
const currentId = ref('')
const bubbles = ref<Bubble[]>([])
const input = ref('')
const sending = ref(false)
let poller: number | null = null

const currentSession = computed(() => sessions.value.find((s) => s.id === currentId.value) || null)
const currentDir = computed(() => currentSession.value?.location?.directory ?? '')
const taskTag = computed(() => (props.taskId ? `JW-Task: ${props.taskId}` : ''))

// 集中会话（跨 VSCode/CLI/Web 已同步）
const synced = ref<OpenCodeSyncedSession[]>([])
const syncedLoading = ref(false)
const syncedDetail = ref<OpenCodeSyncedSessionDetail | null>(null)
const sourceMeta: Record<string, { label: string; type: '' | 'success' | 'info' | 'warning' }> = {
  opencode: { label: 'OpenCode', type: 'success' },
  pi: { label: 'Pi', type: 'warning' },
  vscode: { label: 'VSCode', type: '' },
  cli: { label: 'CLI', type: 'warning' },
  web: { label: 'Web', type: 'info' },
}

// 切换项目：重置连接与会话态
watch(
  () => props.projectId,
  () => {
    stopPolling()
    connected.value = false
    sessions.value = []
    currentId.value = ''
    bubbles.value = []
    ws.value = null
  },
)

async function generate() {
  if (!props.projectId) return ElMessage.warning('请先选择项目')
  building.value = true
  try {
    ws.value = await opencodeApi.buildWorkspace(props.projectId)
    serveUrl.value = ws.value.defaultServeUrl
    ElMessage.success('已生成受治理配置')
  } catch {
    ElMessage.error('生成配置失败')
  } finally {
    building.value = false
  }
}

async function copy(text: string, label: string) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(`${label}已复制`)
  } catch {
    ElMessage.error('复制失败，请手动选择')
  }
}

async function connect() {
  connecting.value = true
  try {
    setServeUrl(serveUrl.value)
    const h = await opencodeApi.health()
    connected.value = !!h.healthy
    if (connected.value) {
      await refreshSessions()
      ElMessage.success('已连接本机 OpenCode')
    } else {
      ElMessage.warning('serve 无响应')
    }
  } catch {
    connected.value = false
    ElMessage.error('连接失败：请确认已在 checkout 目录运行启动命令，且带 --cors')
  } finally {
    connecting.value = false
  }
}

async function refreshSessions() {
  sessions.value = await opencodeApi.listSessions()
}

async function newSession() {
  try {
    const s = await opencodeApi.createSession()
    await refreshSessions()
    currentId.value = s.id
    await loadMessages()
  } catch {
    ElMessage.error('新建会话失败')
  }
}

async function onSelectSession() {
  if (currentId.value) await loadMessages()
}

function buildBubbles(items: OpenCodeLogItem[]): Bubble[] {
  const out: Bubble[] = []
  for (const it of items) {
    if (it.type === 'user') {
      out.push({ role: 'user', text: it.text ?? '', tools: [] })
      continue
    }
    if (it.type === 'assistant') {
      const b: Bubble = { role: 'assistant', text: '', tools: [] }
      for (const p of it.content ?? []) {
        if (p.type === 'text' && p.text) b.text += p.text
        else if (p.type === 'tool' && p.name) b.tools.push(`🔧 ${p.name}`)
      }
      if (b.text || b.tools.length) out.push(b)
    }
  }
  return out
}

function isDone(items: OpenCodeLogItem[]): boolean {
  const envelopes = items.filter((i) => i.type === 'assistant')
  const last = envelopes[envelopes.length - 1]
  if (!last) return false
  if (last.error) return true
  return !!last.finish || !!last.time?.completed
}

async function loadMessages() {
  if (!currentId.value) return
  const items = await opencodeApi.messages(currentId.value)
  bubbles.value = buildBubbles(items)
  return isDone(items)
}

function stopPolling() {
  if (poller !== null) {
    window.clearInterval(poller)
    poller = null
  }
}

async function send() {
  const text = input.value.trim()
  if (!text) return
  if (!currentId.value) return ElMessage.warning('请先选择或新建会话')
  // 绑定任务时软性注入 JW-Task 约定（本机 robust 打标仍靠 aic opencode sync --task）
  const payload = props.taskId
    ? `${text}\n\n（完成后提交信息请包含一行：${taskTag.value}）`
    : text
  sending.value = true
  bubbles.value.push({ role: 'user', text, tools: [] })
  input.value = ''
  try {
    await opencodeApi.prompt(currentId.value, payload)
    let ticks = 0
    stopPolling()
    poller = window.setInterval(async () => {
      ticks += 1
      try {
        const done = await loadMessages()
        if (done || ticks > 80) {
          stopPolling()
          sending.value = false
        }
      } catch {
        stopPolling()
        sending.value = false
      }
    }, 1500)
  } catch {
    ElMessage.error('发送失败')
    sending.value = false
  }
}

async function loadSynced() {
  syncedLoading.value = true
  try {
    synced.value = await opencodeApi.syncedSessions(
      props.projectId ? { projectId: props.projectId } : undefined,
    )
  } catch {
    ElMessage.error('加载集中会话失败')
  } finally {
    syncedLoading.value = false
  }
}

async function openSynced(row: OpenCodeSyncedSession) {
  try {
    syncedDetail.value = await opencodeApi.syncedSessionDetail(row.id)
  } catch {
    ElMessage.error('加载会话详情失败')
  }
}

function fmtTime(t: string | null): string {
  return t ? new Date(t).toLocaleString() : '—'
}

onBeforeUnmount(stopPolling)
</script>

<template>
  <div class="ocp">
    <!-- 绑定任务提示 -->
    <div v-if="taskTag" class="ocp__task">
      <span>关联任务，提交请带：</span>
      <code>{{ taskTag }}</code>
      <el-button link type="primary" size="small" @click="copy(taskTag, '任务标记')">复制</el-button>
    </div>

    <!-- 配置生成（折叠） -->
    <el-collapse class="ocp__collapse">
      <el-collapse-item title="生成受治理配置（首次使用 / 更新令牌）" name="cfg">
        <el-button type="primary" size="small" :loading="building" @click="generate">生成配置</el-button>
        <template v-if="ws">
          <p class="hint">
            把片段写入 checkout 的 <code>opencode.jsonc</code>，在该目录运行启动命令（带 <code>--cors</code>）。
            <strong>令牌仅此次返回。</strong>
          </p>
          <div class="field">
            <div class="field__head"><span>opencode.jsonc</span>
              <el-button link type="primary" size="small" @click="copy(configText, '配置')">复制</el-button>
            </div>
            <pre class="code">{{ configText }}</pre>
          </div>
          <div class="field">
            <div class="field__head"><span>启动命令</span>
              <el-button link type="primary" size="small" @click="copy(ws.launchCommand, '启动命令')">复制</el-button>
            </div>
            <pre class="code code--one">{{ ws.launchCommand }}</pre>
          </div>
          <div class="field">
            <div class="field__head"><span>访问令牌（一次性）</span>
              <el-button link type="primary" size="small" @click="copy(ws.token, '令牌')">复制</el-button>
            </div>
            <pre class="code code--one">{{ ws.token }}</pre>
          </div>
        </template>
      </el-collapse-item>
    </el-collapse>

    <!-- 连接 -->
    <div class="ocp__conn">
      <el-input v-model="serveUrl" size="small" style="width: 190px" placeholder="http://127.0.0.1:4599" />
      <el-button size="small" :loading="connecting" @click="connect">连接</el-button>
      <el-tag :type="connected ? 'success' : 'info'" size="small">{{ connected ? '已连接' : '未连接' }}</el-tag>
    </div>

    <!-- 会话对话 -->
    <template v-if="connected">
      <div class="ocp__sess">
        <el-select v-model="currentId" size="small" placeholder="选择会话" style="flex: 1" @change="onSelectSession">
          <el-option v-for="s in sessions" :key="s.id" :label="s.title || s.id" :value="s.id" />
        </el-select>
        <el-button size="small" @click="newSession">新建</el-button>
        <el-button size="small" text @click="refreshSessions">刷新</el-button>
      </div>
      <div v-if="currentDir" class="ocp__dir">工作目录：{{ currentDir }}</div>

      <div class="chat">
        <el-empty v-if="!bubbles.length" :image-size="44" description="选择会话或发送消息（驱动本机 checkout）" />
        <div v-for="(b, i) in bubbles" :key="i" class="msg" :class="`msg--${b.role}`">
          <div class="msg__role">{{ b.role === 'user' ? '我' : 'OC' }}</div>
          <div class="msg__bubble">
            <div v-for="(t, j) in b.tools" :key="j" class="msg__tool">{{ t }}</div>
            <p v-if="b.text" class="msg__text">{{ b.text }}</p>
          </div>
        </div>
      </div>
      <div class="composer">
        <el-input
          v-model="input" type="textarea" :rows="3" resize="none"
          placeholder="给 OpenCode 下达任务，Enter 发送（Shift+Enter 换行）"
          @keydown.enter.exact.prevent="send"
        />
        <div class="composer__actions">
          <el-button type="primary" size="small" :loading="sending" :disabled="!currentId" @click="send">发送</el-button>
          <span v-if="sending" class="composer__tip">OpenCode 执行中…</span>
        </div>
      </div>
    </template>
    <el-empty v-else :image-size="48" description="连接本机 OpenCode serve 后开始会话" />

    <!-- 集中会话（折叠） -->
    <el-collapse class="ocp__collapse" @change="(v: unknown) => (v as string[]).includes('sync') && loadSynced()">
      <el-collapse-item name="sync">
        <template #title>
          集中会话（跨 VSCode / CLI / Web，已同步）
          <span class="hint" style="margin-left: 8px">本机跑 <code>aic opencode sync --watch</code> 持续上报</span>
        </template>
        <el-button size="small" :loading="syncedLoading" @click="loadSynced">刷新</el-button>
        <el-table :data="synced" size="small" style="margin-top: 8px; cursor: pointer" @row-click="openSynced">
          <el-table-column label="来源" width="90">
            <template #default="{ row }">
              <el-tag :type="(sourceMeta[row.source] || {}).type || 'info'" size="small">
                {{ (sourceMeta[row.source] || {}).label || row.source }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="title" label="会话" min-width="140" show-overflow-tooltip />
          <el-table-column prop="model" label="模型" width="130" show-overflow-tooltip />
          <el-table-column prop="user" label="用户" width="80" />
          <el-table-column label="最近活动" width="160">
            <template #default="{ row }">{{ fmtTime(row.lastActivityAt) }}</template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!synced.length && !syncedLoading" :image-size="40" description="暂无已同步会话" />

        <div v-if="syncedDetail" class="synced-detail">
          <div class="synced-detail__head">
            <span>{{ syncedDetail.title || syncedDetail.id }} · {{ syncedDetail.messages.length }} 条</span>
            <el-button link type="primary" size="small" @click="syncedDetail = null">收起</el-button>
          </div>
          <div v-for="(m, i) in syncedDetail.messages" :key="i" class="msg" :class="`msg--${m.role}`">
            <div class="msg__role">{{ m.role === 'user' ? '我' : 'OC' }}</div>
            <div class="msg__bubble">
              <div v-for="(t, j) in m.tools" :key="j" class="msg__tool">🔧 {{ t }}</div>
              <p v-if="m.text" class="msg__text">{{ m.text }}</p>
            </div>
          </div>
        </div>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<style scoped>
.ocp { display: flex; flex-direction: column; gap: 10px; height: 100%; overflow: auto; padding: 10px; }
.ocp__task { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--color-text-secondary); background: var(--color-primary-soft); padding: 6px 8px; border-radius: var(--radius-md); }
.ocp__task code { font-family: var(--font-mono); color: var(--color-primary); }
.ocp__collapse { border: 1px solid var(--color-border); border-radius: var(--radius-md); }
.ocp__collapse :deep(.el-collapse-item__header) { font-size: 13px; padding: 0 10px; }
.ocp__collapse :deep(.el-collapse-item__content) { padding: 8px 10px; }
.ocp__conn { display: flex; align-items: center; gap: 8px; }
.ocp__sess { display: flex; align-items: center; gap: 6px; }
.ocp__dir { font-size: 12px; color: var(--color-text-tertiary); font-family: var(--font-mono); }
.hint { margin: 8px 0 0; font-size: 12px; color: var(--color-text-secondary); line-height: 1.6; }
.hint code { font-family: var(--font-mono); color: var(--color-primary); }
.field { margin-top: 10px; }
.field__head { display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: var(--color-text-secondary); margin-bottom: 4px; }
.code { margin: 0; padding: 10px 12px; background: var(--color-bg); border: 1px solid var(--color-border); border-radius: var(--radius-md); font-family: var(--font-mono); font-size: 11.5px; line-height: 1.6; color: var(--color-text); white-space: pre-wrap; word-break: break-all; max-height: 220px; overflow: auto; }
.code--one { white-space: pre-wrap; }
.chat { flex: 1; min-height: 180px; overflow: auto; display: flex; flex-direction: column; gap: 12px; padding: 4px; }
.msg { display: flex; gap: 8px; }
.msg--user { flex-direction: row-reverse; }
.msg__role { flex-shrink: 0; width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 11px; color: #fff; background: var(--color-text-tertiary); }
.msg--assistant .msg__role { background: var(--color-primary); }
.msg__bubble { max-width: 82%; background: var(--color-bg); border: 1px solid var(--color-border); border-radius: var(--radius-md); padding: 8px 10px; }
.msg--user .msg__bubble { background: var(--color-primary-soft); }
.msg__tool { font-family: var(--font-mono); font-size: 11.5px; color: var(--color-text-secondary); margin-bottom: 4px; }
.msg__text { margin: 0; white-space: pre-wrap; word-break: break-word; font-size: 13px; color: var(--color-text); }
.composer { border-top: 1px solid var(--color-border); padding-top: 10px; }
.composer__actions { display: flex; align-items: center; gap: 10px; margin-top: 8px; }
.composer__tip { font-size: 12px; color: var(--color-text-tertiary); }
.synced-detail { margin-top: 12px; border-top: 1px solid var(--color-border); padding-top: 10px; display: flex; flex-direction: column; gap: 10px; }
.synced-detail__head { display: flex; justify-content: space-between; align-items: center; font-size: 12.5px; color: var(--color-text-secondary); }
</style>
