<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import { projectApi } from '@/api/projects'
import { repoApi } from '@/api/repo'
import { knowledgeApi } from '@/api/knowledge'
import { workbenchApi } from '@/api/workbench'
import { taskApi } from '@/api/tasks'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import monaco, { languageForPath } from '@/utils/monaco'
import OpenCodeAgentPanel from '@/components/workbench/OpenCodeAgentPanel.vue'
import PiAgentPanel from '@/components/workbench/PiAgentPanel.vue'
import type {
  AgentTaskSummary,
  KnowledgeBindingSummary,
  Project,
  RepoCommit,
  RepoNode,
  SearchHit,
  WorkbenchAskResponse,
} from '@/types'

type AgentKind = 'builtin' | 'opencode' | 'pi'

interface Tab {
  key: string
  kind: 'code' | 'doc'
  path: string
  title: string
  editable: boolean
  original: string
  dirty: boolean
}
interface ChatMsg {
  role: 'user' | 'assistant'
  text: string
  via?: string
  model?: string
  code?: string // codegen 结果，供"应用到编辑器"
}

const router = useRouter()
const auth = useAuthStore()

// ---- 顶部：项目 / 分支 / Agent / 关联任务 ----
const projects = ref<Project[]>([])
const projectId = ref('')
const branches = ref<string[]>([])
const ref_ = ref('main')
const targetBranch = ref('')
const treeKey = ref(0)
const leftTab = ref<'code' | 'commits' | 'kb'>('code')

// 代码 Agent 选择：内建网关助手 / OpenCode / Pi
const agent = ref<AgentKind>('builtin')
// 关联平台任务（可选）：绑定后提交打 JW-Task、提交记录按任务过滤
const taskId = ref('')
const projectTasks = ref<AgentTaskSummary[]>([])

// ---- 提交记录（同屏可见）----
const commits = ref<RepoCommit[]>([])
const commitsLoading = ref(false)

// ---- 中栏：Monaco 多标签 ----
const editorEl = ref<HTMLElement | null>(null)
const editor = shallowRef<monaco.editor.IStandaloneCodeEditor | null>(null)
const models = new Map<string, monaco.editor.ITextModel>()
const tabs = ref<Tab[]>([])
const activeKey = ref('')
const saving = ref(false)
const lastCommitUrl = ref('')
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const treeProps: any = { label: 'name', isLeaf: (d: RepoNode) => d.type === 'blob' }

// ---- 知识库 ----
const bindings = ref<KnowledgeBindingSummary[]>([])
const selectedCollections = ref<string[]>([])
const kbQuery = ref('')
const kbHits = ref<SearchHit[]>([])
const kbSearching = ref(false)

// ---- 右栏：AI ----
const contextSources = ref<string[]>(['repo', 'readme'])
const useCurrentFile = ref(true)
const question = ref('')
const messages = ref<ChatMsg[]>([])
const sending = ref(false)
const contextOptions = [
  { label: '当前仓库', value: 'repo' },
  { label: 'README/文档', value: 'readme' },
  { label: '测试代码', value: 'test' },
]

async function loadProjects() {
  try {
    projects.value = await projectApi.list()
    if (projects.value.length) {
      projectId.value = projects.value[0].id
      await onProjectChange()
    }
  } catch {
    ElMessage.error('加载项目失败')
  }
}

async function onProjectChange() {
  targetBranch.value = `ai/edit-${auth.user?.username ?? 'me'}`
  taskId.value = ''
  try {
    const bs = await repoApi.branches(projectId.value)
    branches.value = bs.map((b) => b.name)
    ref_.value = bs.find((b) => b.default)?.name || bs[0]?.name || 'main'
  } catch {
    branches.value = []
    ref_.value = 'main'
    ElMessage.warning('读取分支失败：确认项目已绑定可访问的 GitLab')
  }
  try {
    bindings.value = await knowledgeApi.bindings(projectId.value)
  } catch {
    bindings.value = []
  }
  selectedCollections.value = []
  kbHits.value = []
  await loadTasks()
  resetWorkspace()
  loadCommits()
}

// 关联任务：拉当前项目的任务供绑定
async function loadTasks() {
  try {
    const all = await taskApi.list()
    projectTasks.value = all.filter((t) => t.projectId === projectId.value)
  } catch {
    projectTasks.value = []
  }
}

// 提交记录：绑任务→按 JW-Task 跨分支关联；否则→当前分支近期提交
async function loadCommits() {
  if (!projectId.value) return
  commitsLoading.value = true
  try {
    commits.value = taskId.value
      ? await taskApi.commits(taskId.value)
      : await repoApi.commits(projectId.value, ref_.value)
  } catch {
    commits.value = []
  } finally {
    commitsLoading.value = false
  }
}

function onTaskChange() {
  loadCommits()
}

function onBranchChange() {
  resetWorkspace()
  loadCommits()
}

function resetWorkspace() {
  tabs.value = []
  activeKey.value = ''
  models.forEach((m) => m.dispose())
  models.clear()
  editor.value?.setModel(null)
  treeKey.value += 1
}

// ---- 文件树 ----
// eslint-disable-next-line @typescript-eslint/no-explicit-any
async function loadNode(node: any, resolve: (data: RepoNode[]) => void) {
  if (!projectId.value) return resolve([])
  const path = node.level === 0 ? '' : (node.data as RepoNode).path
  try {
    resolve(await repoApi.tree(projectId.value, ref_.value, path))
  } catch {
    resolve([])
  }
}
function onNodeClick(data: RepoNode) {
  if (data.type === 'blob') openFile(data.path)
}

function activate(key: string) {
  activeKey.value = key
  const model = models.get(key)
  const tab = tabs.value.find((t) => t.key === key)
  if (editor.value && model) {
    editor.value.setModel(model)
    editor.value.updateOptions({ readOnly: !(tab?.editable ?? false) })
  }
}

async function openFile(path: string) {
  const key = `code:${path}`
  if (models.has(key)) return activate(key)
  try {
    const f = await repoApi.file(projectId.value, path, ref_.value)
    const model = monaco.editor.createModel(f.content, languageForPath(path))
    models.set(key, model)
    const tab: Tab = { key, kind: 'code', path, title: path.split('/').pop() || path, editable: f.editable, original: f.content, dirty: false }
    model.onDidChangeContent(() => {
      tab.dirty = model.getValue() !== tab.original
      tabs.value = [...tabs.value]
    })
    tabs.value.push(tab)
    activate(key)
    if (!f.editable) ElMessage.info('该文件为二进制或过大，仅只读查看')
  } catch {
    ElMessage.error('打开文件失败')
  }
}

function closeTab(key: string) {
  const idx = tabs.value.findIndex((t) => t.key === key)
  if (idx < 0) return
  models.get(key)?.dispose()
  models.delete(key)
  tabs.value.splice(idx, 1)
  if (activeKey.value === key) {
    const next = tabs.value[idx] || tabs.value[idx - 1]
    if (next) activate(next.key)
    else {
      activeKey.value = ''
      editor.value?.setModel(null)
    }
  }
}

function activeTab(): Tab | undefined {
  return tabs.value.find((t) => t.key === activeKey.value)
}

async function save() {
  const tab = activeTab()
  const model = models.get(activeKey.value)
  if (!tab || !model || tab.kind !== 'code') return ElMessage.warning('请先选中一个代码文件')
  if (!tab.editable) return ElMessage.warning('只读文件无法保存')
  if (!targetBranch.value.startsWith('ai/')) return ElMessage.error('目标分支必须为 ai/ 前缀')
  saving.value = true
  try {
    // 绑定任务时追加 JW-Task 提交尾注，纳入平台任务↔提交关联
    const message = taskId.value
      ? `edit ${tab.path} via 工作台\n\nJW-Task: ${taskId.value}`
      : `edit ${tab.path} via 工作台`
    const res = await repoApi.commit(projectId.value, {
      path: tab.path, content: model.getValue(),
      message, branch: targetBranch.value, baseBranch: ref_.value,
    })
    tab.original = model.getValue()
    tab.dirty = false
    tabs.value = [...tabs.value]
    lastCommitUrl.value = res.webUrl
    ElMessage.success(`已提交到 ${res.branch}（${res.id}）`)
    loadCommits()
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    ElMessage.error(`提交失败：${detail ?? '请重试'}`)
  } finally {
    saving.value = false
  }
}

// ---- 知识库 ----
async function kbSearch() {
  if (!kbQuery.value.trim()) return
  kbSearching.value = true
  try {
    const col = selectedCollections.value[0]
    const resp = await knowledgeApi.testSearch(kbQuery.value.trim(), col)
    kbHits.value = resp.hits
  } catch {
    ElMessage.error('检索失败')
  } finally {
    kbSearching.value = false
  }
}
function openDoc(hit: SearchHit) {
  const key = `doc:${hit.url}`
  if (models.has(key)) return activate(key)
  const md = `# ${hit.title}\n\n**章节**：${hit.section}\n**更新**：${hit.updatedAt}\n**权限**：${hit.permission}\n\n[打开原文档](${hit.url})\n\n> 说明：知识库全文内容为后续能力，此处展示检索命中的元数据与链接。`
  const model = monaco.editor.createModel(md, 'markdown')
  models.set(key, model)
  tabs.value.push({ key, kind: 'doc', path: hit.url, title: hit.title, editable: false, original: md, dirty: false })
  activate(key)
}

// ---- AI ----
function currentFilePayload() {
  const tab = activeTab()
  const model = models.get(activeKey.value)
  if (useCurrentFile.value && tab && tab.kind === 'code' && model) {
    return { path: tab.path, content: model.getValue() }
  }
  return undefined
}

async function runAi(taskType: 'code_qa' | 'doc_gen' | 'codegen') {
  const q = question.value.trim()
  if (!q) return ElMessage.warning('请输入需求/问题')
  if (!projectId.value) return ElMessage.warning('请先选择项目')
  messages.value.push({ role: 'user', text: q })
  sending.value = true
  try {
    const resp: WorkbenchAskResponse = await workbenchApi.ask({
      projectId: projectId.value, branch: ref_.value, taskType, question: q,
      contextSources: contextSources.value, collections: selectedCollections.value,
      currentFile: currentFilePayload(),
    })
    const msg: ChatMsg = { role: 'assistant', text: resp.answer, via: resp.via, model: resp.model }
    if (taskType === 'codegen' && resp.via === 'gateway') msg.code = stripFence(resp.answer)
    messages.value.push(msg)
    question.value = ''
    if (resp.via === 'demo' && resp.notice) ElMessage.warning(`${resp.notice}，本次为演示回答`)
  } catch {
    ElMessage.error('请求失败')
  } finally {
    sending.value = false
  }
}

function stripFence(text: string): string {
  let t = text.trim()
  if (t.startsWith('```')) {
    t = t.replace(/^```[^\n]*\n/, '')
    if (t.endsWith('```')) t = t.slice(0, -3)
  }
  return t.trimEnd()
}

function applyToEditor(code: string) {
  const tab = activeTab()
  const model = models.get(activeKey.value)
  if (!tab || !model || tab.kind !== 'code') return ElMessage.warning('请先打开要写入的代码文件')
  model.setValue(code)
  ElMessage.success('已写入编辑器，请复核后保存并提交')
}

async function generateTask() {
  const q = question.value.trim() || '（在工作台发起）'
  if (!projectId.value) return
  try {
    const task = await taskApi.create({ projectId: projectId.value, type: 'bugfix', mode: 'coordination', branch: ref_.value, description: q })
    ElMessage.success(`已创建并关联任务 ${task.id}`)
    await loadTasks()
    taskId.value = task.id
    loadCommits()
  } catch {
    ElMessage.error('创建任务失败')
  }
}

function openCommit(c: RepoCommit) {
  if (c.webUrl) window.open(c.webUrl, '_blank')
}

onMounted(() => {
  if (editorEl.value) {
    editor.value = monaco.editor.create(editorEl.value, {
      value: '', language: 'plaintext', readOnly: true, automaticLayout: true,
      fontSize: 13, minimap: { enabled: false }, scrollBeyondLastLine: false,
    })
    editor.value.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => save())
  }
  loadProjects()
})
onBeforeUnmount(() => {
  models.forEach((m) => m.dispose())
  models.clear()
  editor.value?.dispose()
})
</script>

<template>
  <div class="dev">
    <!-- 顶栏 -->
    <div class="dev__bar">
      <el-select v-model="projectId" placeholder="选择项目" style="width: 180px" @change="onProjectChange">
        <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
      <el-select v-model="ref_" placeholder="分支" style="width: 130px" @change="onBranchChange">
        <el-option v-for="b in branches" :key="b" :label="b" :value="b" />
      </el-select>
      <el-select v-model="taskId" placeholder="关联任务(可选)" clearable style="width: 200px" @change="onTaskChange">
        <el-option
          v-for="t in projectTasks" :key="t.id"
          :label="`${t.id.slice(0, 12)} · ${t.type}`" :value="t.id"
        />
      </el-select>
      <el-input v-model="targetBranch" style="width: 170px" placeholder="ai/edit-xxx">
        <template #prepend>提交到</template>
      </el-input>
      <div class="dev__spacer" />
      <span class="dev__agent-label">代码 Agent</span>
      <el-radio-group v-model="agent" size="small">
        <el-tooltip content="平台内建·走模型网关：问答/生成文档/改代码→应用到编辑器→提交 ai/* 分支" placement="bottom">
          <el-radio-button value="builtin">内建助手</el-radio-button>
        </el-tooltip>
        <el-tooltip content="本机 OpenCode serve·直接改本地 checkout；平台经会话同步/审计治理" placement="bottom">
          <el-radio-button value="opencode">OpenCode</el-radio-button>
        </el-tooltip>
        <el-tooltip content="本机 Pi·终端运行；平台经配置治理 + aic pi sync 同步会话" placement="bottom">
          <el-radio-button value="pi">Pi</el-radio-button>
        </el-tooltip>
      </el-radio-group>
      <el-link v-if="lastCommitUrl" :href="lastCommitUrl" target="_blank" type="success">查看提交</el-link>
      <el-button v-if="agent === 'builtin'" type="primary" :loading="saving" :disabled="!activeTab()?.dirty" @click="save">
        保存并提交
      </el-button>
    </div>

    <div class="dev__body">
      <!-- 左：资源 -->
      <aside class="dev__left">
        <el-tabs v-model="leftTab" class="left-tabs">
          <el-tab-pane label="代码" name="code">
            <div class="left-scroll">
              <el-tree
                :key="treeKey" lazy :load="loadNode" :props="treeProps" node-key="path"
                :expand-on-click-node="false" @node-click="onNodeClick"
              >
                <template #default="{ data }">
                  <span class="node">
                    <el-icon v-if="data.type === 'tree'"><Folder /></el-icon>
                    <el-icon v-else><Document /></el-icon>
                    {{ data.name }}
                  </span>
                </template>
              </el-tree>
              <el-empty v-if="!projectId" :image-size="46" description="选择项目查看代码" />
            </div>
          </el-tab-pane>

          <el-tab-pane label="提交" name="commits">
            <div class="left-scroll">
              <div class="kb-hint">
                {{ taskId ? `任务 ${taskId.slice(0, 12)} 的关联提交（跨分支 JW-Task）` : `分支 ${ref_} 近期提交` }}
                <el-button link type="primary" size="small" :loading="commitsLoading" @click="loadCommits">刷新</el-button>
              </div>
              <ul class="commits">
                <li v-for="c in commits" :key="c.id" class="commit" @click="openCommit(c)">
                  <div class="commit__title">{{ c.title }}</div>
                  <div class="commit__meta">
                    <code>{{ c.id }}</code> · {{ c.author }} · {{ c.authoredAt ? new Date(c.authoredAt).toLocaleString() : '' }}
                  </div>
                </li>
              </ul>
              <el-empty v-if="!commits.length && !commitsLoading" :image-size="46" description="暂无提交记录" />
            </div>
          </el-tab-pane>

          <el-tab-pane label="知识库" name="kb">
            <div class="left-scroll">
              <div class="kb-hint">勾选集合纳入 AI 上下文：</div>
              <el-checkbox-group v-model="selectedCollections" class="kb-cols">
                <el-checkbox v-for="b in bindings" :key="b.id" :value="b.collectionName">
                  {{ b.collectionName }}
                  <el-tag size="small" effect="plain">{{ b.connectorName }}</el-tag>
                </el-checkbox>
              </el-checkbox-group>
              <el-empty v-if="!bindings.length" :image-size="46" description="该项目未绑定知识库" />
              <el-input
                v-model="kbQuery" placeholder="检索文档关键词" size="small" style="margin-top: 10px" clearable
                @keyup.enter="kbSearch"
              >
                <template #append><el-button :loading="kbSearching" @click="kbSearch">搜</el-button></template>
              </el-input>
              <ul class="kb-hits">
                <li v-for="(h, i) in kbHits" :key="i" class="kb-hit" @click="openDoc(h)">
                  <div class="kb-hit__title">{{ h.title }}</div>
                  <div class="kb-hit__meta">
                    {{ h.section }} ·
                    <el-tag :type="h.permission === 'allowed' ? 'success' : 'info'" size="small" effect="plain">
                      {{ h.permission === 'allowed' ? '可访问' : '已过滤' }}
                    </el-tag>
                  </div>
                </li>
              </ul>
            </div>
          </el-tab-pane>
        </el-tabs>
      </aside>

      <!-- 中：编辑器 -->
      <div class="dev__center">
        <div v-if="tabs.length" class="tabs">
          <button
            v-for="t in tabs" :key="t.key" class="tab" :class="{ 'tab--active': t.key === activeKey }"
            @click="activate(t.key)"
          >
            <span>{{ t.title }}</span>
            <span v-if="t.dirty" class="tab__dot">●</span>
            <span v-if="t.kind === 'doc'" class="tab__ro">文档</span>
            <el-icon class="tab__close" @click.stop="closeTab(t.key)"><Close /></el-icon>
          </button>
        </div>
        <div v-show="tabs.length" ref="editorEl" class="editor" />
        <el-empty v-if="!tabs.length" description="从左侧打开代码文件或知识库文档" />
      </div>

      <!-- 右：Agent 面板（随所选 Agent 切换）-->
      <aside class="dev__right">
        <!-- 内建网关助手 -->
        <template v-if="agent === 'builtin'">
          <div class="ai-ctx">
            <el-checkbox v-model="useCurrentFile" size="small">带上当前文件</el-checkbox>
            <el-checkbox-group v-model="contextSources" size="small" class="ai-src">
              <el-checkbox v-for="o in contextOptions" :key="o.value" :value="o.value">{{ o.label }}</el-checkbox>
            </el-checkbox-group>
            <div v-if="selectedCollections.length" class="ai-cols">知识库：{{ selectedCollections.join('、') }}</div>
          </div>

          <div class="ai-chat">
            <el-empty v-if="!messages.length" :image-size="48" description="问答 / 生成文档 / 生成改代码" />
            <div v-for="(m, i) in messages" :key="i" class="msg" :class="`msg--${m.role}`">
              <div class="msg__role">{{ m.role === 'user' ? '我' : 'AI' }}</div>
              <div class="msg__bubble">
                <el-tag v-if="m.role === 'assistant' && m.via" :type="m.via === 'gateway' ? 'success' : 'info'" size="small" effect="light" class="msg__tag">
                  {{ m.via === 'gateway' ? (m.model || '模型') : '演示回答' }}
                </el-tag>
                <pre class="msg__text">{{ m.text }}</pre>
                <el-button v-if="m.code" size="small" type="primary" plain @click="applyToEditor(m.code)">应用到编辑器</el-button>
              </div>
            </div>
          </div>

          <div class="ai-input">
            <el-input v-model="question" type="textarea" :rows="3" resize="none" placeholder="描述你的问题 / 文档 / 代码需求" />
            <div class="ai-actions">
              <el-button size="small" type="primary" :loading="sending" @click="runAi('code_qa')">问答</el-button>
              <el-button size="small" :loading="sending" @click="runAi('doc_gen')">生成文档</el-button>
              <el-button size="small" :loading="sending" @click="runAi('codegen')">生成/改代码</el-button>
              <el-button size="small" @click="generateTask">生成任务</el-button>
            </div>
          </div>
        </template>

        <!-- OpenCode（本机 serve，驱动本地 checkout）-->
        <div v-else-if="agent === 'opencode'" class="agent-wrap">
          <OpenCodeAgentPanel :project-id="projectId" :task-id="taskId || undefined" />
        </div>

        <!-- Pi（终端运行 + 配置治理）-->
        <div v-else class="agent-wrap">
          <PiAgentPanel :project-id="projectId" :task-id="taskId || undefined" />
        </div>

        <div class="ai-foot">
          <span>本工作台动作已记入审计</span>
          <el-link type="primary" :underline="false" @click="router.push('/audit')">查看审计</el-link>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.dev { display: flex; flex-direction: column; gap: 10px; }
.dev__bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.dev__spacer { flex: 1; }
.dev__agent-label { font-size: 12px; color: var(--color-text-secondary); }
.dev__body {
  display: flex; gap: 10px; height: 64vh;
  border: 1px solid var(--color-border); border-radius: var(--radius-lg);
  background: var(--color-surface); overflow: hidden;
}
.dev__left { width: 250px; flex-shrink: 0; border-right: 1px solid var(--color-border); display: flex; flex-direction: column; }
.left-tabs { display: flex; flex-direction: column; height: 100%; }
.left-tabs :deep(.el-tabs__content) { flex: 1; overflow: hidden; }
.left-tabs :deep(.el-tab-pane) { height: 100%; }
.left-scroll { height: 100%; overflow: auto; padding: 6px 8px; }
.node { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; }
.kb-hint { font-size: 12px; color: var(--color-text-tertiary); margin-bottom: 6px; }
.kb-cols { display: flex; flex-direction: column; gap: 2px; }
.kb-hits { list-style: none; margin: 10px 0 0; padding: 0; }
.kb-hit { padding: 6px 8px; border-radius: var(--radius-md); cursor: pointer; }
.kb-hit:hover { background: var(--color-bg); }
.kb-hit__title { font-size: 13px; color: var(--color-primary); }
.kb-hit__meta { font-size: 12px; color: var(--color-text-tertiary); }
.commits { list-style: none; margin: 0; padding: 0; }
.commit { padding: 7px 8px; border-radius: var(--radius-md); cursor: pointer; border-bottom: 1px solid var(--color-border); }
.commit:hover { background: var(--color-bg); }
.commit__title { font-size: 13px; color: var(--color-text); word-break: break-word; }
.commit__meta { font-size: 11.5px; color: var(--color-text-tertiary); margin-top: 2px; }
.commit__meta code { font-family: var(--font-mono); color: var(--color-primary); }
.dev__center { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.tabs { display: flex; gap: 2px; border-bottom: 1px solid var(--color-border); overflow-x: auto; background: var(--color-bg); }
.tab { display: inline-flex; align-items: center; gap: 6px; padding: 7px 10px; border: none; background: transparent; border-right: 1px solid var(--color-border); cursor: pointer; font-size: 12.5px; white-space: nowrap; color: var(--color-text-secondary); }
.tab--active { background: var(--color-surface); color: var(--color-text); }
.tab__dot { color: var(--color-warning, #e6a23c); }
.tab__ro { font-size: 11px; color: var(--color-text-tertiary); }
.tab__close:hover { color: var(--color-danger, #f56c6c); }
.editor { flex: 1; min-height: 0; }
.dev__right { width: 360px; flex-shrink: 0; border-left: 1px solid var(--color-border); display: flex; flex-direction: column; }
.ai-ctx { padding: 8px 10px; border-bottom: 1px solid var(--color-border); }
.ai-src { display: flex; flex-wrap: wrap; }
.ai-cols { font-size: 12px; color: var(--color-text-tertiary); margin-top: 4px; }
.ai-chat { flex: 1; overflow: auto; padding: 10px; display: flex; flex-direction: column; gap: 12px; }
.msg { display: flex; gap: 8px; }
.msg--user { flex-direction: row-reverse; }
.msg__role { flex-shrink: 0; width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 11px; color: #fff; background: var(--color-text-tertiary); }
.msg--assistant .msg__role { background: var(--color-primary); }
.msg__bubble { max-width: 82%; background: var(--color-bg); border: 1px solid var(--color-border); border-radius: var(--radius-md); padding: 8px 10px; }
.msg--user .msg__bubble { background: var(--color-primary-soft); }
.msg__tag { margin-bottom: 6px; }
.msg__text { margin: 0; white-space: pre-wrap; word-break: break-word; font-family: inherit; font-size: 13px; color: var(--color-text); }
.ai-input { border-top: 1px solid var(--color-border); padding: 10px; }
.ai-actions { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
.ai-foot { border-top: 1px solid var(--color-border); padding: 6px 10px; display: flex; align-items: center; justify-content: space-between; font-size: 11.5px; color: var(--color-text-tertiary); }
.agent-wrap { flex: 1; min-height: 0; overflow: hidden; }
</style>
