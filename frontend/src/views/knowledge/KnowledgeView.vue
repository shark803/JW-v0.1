<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { knowledgeApi } from '@/api/knowledge'
import { projectApi } from '@/api/projects'
import type {
  Collection,
  Connector,
  KnowledgeBindingCreate,
  KnowledgeBindingSummary,
  Project,
  SearchHit,
} from '@/types'
import { bindingStatusMeta, codeDocWeightLabel, permissionModeLabel } from '@/utils/knowledgeMeta'

const projects = ref<Project[]>([])
const projectId = ref('')
const loading = ref(false)
const bindings = ref<KnowledgeBindingSummary[]>([])

const connectors = ref<Connector[]>([])
const collections = ref<Collection[]>([])

const dialog = ref(false)
const submitting = ref(false)
function emptyForm(): KnowledgeBindingCreate {
  return {
    projectId: '',
    connectorId: '',
    collectionId: '',
    permissionMode: 'dual',
    retrieval: { topK: 8, rerank: true, codeDocWeight: 'balanced', expiredDocHandling: 'downgrade' },
    citation: { showTitle: true, showSection: true, showUpdatedAt: true },
  }
}
const form = reactive<KnowledgeBindingCreate>(emptyForm())

// 测试检索结果
const searchDialog = ref(false)
const searchQuery = ref('幂等')
const searching = ref(false)
const hits = ref<SearchHit[]>([])
const filteredCount = ref(0)

function permTag(p: 'allowed' | 'filtered') {
  return p === 'allowed'
    ? { label: '可访问', type: 'success' as const }
    : { label: '已过滤', type: 'info' as const }
}

async function loadProjects() {
  try {
    projects.value = await projectApi.list()
    if (projects.value.length) {
      projectId.value = projects.value[0].id
      await loadBindings()
    }
  } catch {
    ElMessage.error('加载项目失败，请确认后端服务已启动')
  }
}

async function loadBindings() {
  if (!projectId.value) return
  loading.value = true
  try {
    bindings.value = await knowledgeApi.bindings(projectId.value)
  } catch {
    ElMessage.error('加载绑定列表失败')
  } finally {
    loading.value = false
  }
}

async function openCreate() {
  Object.assign(form, emptyForm())
  form.projectId = projectId.value
  collections.value = []
  dialog.value = true
  try {
    connectors.value = await knowledgeApi.connectors()
  } catch {
    ElMessage.error('加载连接器失败')
  }
}

async function onConnectorChange(id: string) {
  form.collectionId = ''
  try {
    collections.value = await knowledgeApi.collections(id)
  } catch {
    ElMessage.error('加载集合失败')
  }
}

async function submitCreate() {
  if (!form.connectorId || !form.collectionId) {
    ElMessage.warning('请选择连接器与文档集合')
    return
  }
  submitting.value = true
  try {
    const created = await knowledgeApi.createBinding({ ...form })
    ElMessage.success(`已绑定集合「${created.collectionName}」`)
    dialog.value = false
    await loadBindings()
  } catch (e: unknown) {
    const status = (e as { response?: { status?: number } })?.response?.status
    ElMessage.error(
      status === 409 ? '该集合已绑定或连接器不可用' : '绑定失败，请确认后端服务可用',
    )
  } finally {
    submitting.value = false
  }
}

async function removeBinding(row: KnowledgeBindingSummary) {
  try {
    await ElMessageBox.confirm(`确认解除对「${row.collectionName}」的绑定？`, '解除绑定', {
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await knowledgeApi.deleteBinding(row.id)
    ElMessage.info('已解除绑定')
    await loadBindings()
  } catch {
    ElMessage.error('操作失败')
  }
}

async function runSearch(collectionId?: string) {
  searching.value = true
  try {
    const resp = await knowledgeApi.testSearch(searchQuery.value, collectionId)
    hits.value = resp.hits
    filteredCount.value = resp.filteredCount
  } catch {
    ElMessage.error('检索失败')
  } finally {
    searching.value = false
  }
}

async function openRowSearch(row: KnowledgeBindingSummary) {
  searchDialog.value = true
  await runSearch(undefined)
  void row
}

onMounted(loadProjects)
</script>

<template>
  <section class="page">
    <header class="page__header">
      <div>
        <h1 class="page__title">文档知识库联动</h1>
      </div>
      <el-button type="primary" :disabled="!projectId" @click="openCreate">新增绑定</el-button>
    </header>

    <div class="bar">
      <span class="bar__label">项目</span>
      <el-select v-model="projectId" style="width: 240px" @change="loadBindings">
        <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
    </div>

    <el-table v-loading="loading" :data="bindings" stripe style="width: 100%">
      <el-table-column prop="connectorName" label="知识库" min-width="160" />
      <el-table-column prop="collectionName" label="集合" min-width="160" />
      <el-table-column label="权限模式" width="130">
        <template #default="{ row }">
          {{ permissionModeLabel[row.permissionMode as keyof typeof permissionModeLabel] }}
        </template>
      </el-table-column>
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag :type="bindingStatusMeta[row.status as keyof typeof bindingStatusMeta].type" disable-transitions>
            {{ bindingStatusMeta[row.status as keyof typeof bindingStatusMeta].label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="最近校验" min-width="180">
        <template #default="{ row }">{{ row.lastVerifiedAt ?? '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="170" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openRowSearch(row as unknown as KnowledgeBindingSummary)">
            测试检索
          </el-button>
          <el-button link type="danger" size="small" @click="removeBinding(row as unknown as KnowledgeBindingSummary)">
            解绑
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新增绑定对话框（PRD §15.3 / §17.11） -->
    <el-dialog v-model="dialog" title="新增知识库绑定" width="600px">
      <el-form label-width="110px" label-position="right">
        <el-form-item label="知识库连接器" required>
          <el-select v-model="form.connectorId" style="width: 100%" @change="onConnectorChange">
            <el-option
              v-for="c in connectors"
              :key="c.id"
              :label="c.name + (c.available ? '' : '（不可用）')"
              :value="c.id"
              :disabled="!c.available"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="文档集合" required>
          <el-select v-model="form.collectionId" style="width: 100%" placeholder="先选择连接器">
            <el-option
              v-for="c in collections"
              :key="c.id"
              :label="`${c.name}（${c.docCount} 篇）`"
              :value="c.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="权限模式">
          <el-radio-group v-model="form.permissionMode">
            <el-radio value="inherit_kb">继承知识库</el-radio>
            <el-radio value="inherit_project">继承项目</el-radio>
            <el-radio value="dual">双重校验（推荐）</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-divider content-position="left">检索策略</el-divider>
        <el-form-item label="topK">
          <el-input-number v-model="form.retrieval.topK" :min="1" :max="50" />
        </el-form-item>
        <el-form-item label="重排序 rerank">
          <el-switch v-model="form.retrieval.rerank" />
        </el-form-item>
        <el-form-item label="代码/文档权重">
          <el-radio-group v-model="form.retrieval.codeDocWeight">
            <el-radio v-for="(l, v) in codeDocWeightLabel" :key="v" :value="v">{{ l }}</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-divider content-position="left">引用策略</el-divider>
        <el-form-item label="引用展示">
          <el-checkbox v-model="form.citation.showTitle">文档标题</el-checkbox>
          <el-checkbox v-model="form.citation.showSection">章节</el-checkbox>
          <el-checkbox v-model="form.citation.showUpdatedAt">更新时间</el-checkbox>
        </el-form-item>

        <el-divider content-position="left">测试检索（保存前校验）</el-divider>
        <el-form-item label="检索词">
          <el-input v-model="searchQuery" style="max-width: 300px">
            <template #append>
              <el-button :loading="searching" @click="runSearch(form.collectionId || undefined)">
                测试
              </el-button>
            </template>
          </el-input>
        </el-form-item>
        <el-form-item v-if="hits.length" label="命中预览">
          <div class="hits">
            <div v-for="h in hits" :key="h.url" class="hit">
              <span class="hit__title">{{ h.title }} · {{ h.section }}</span>
              <span class="hit__score">{{ h.score.toFixed(2) }}</span>
              <el-tag :type="permTag(h.permission).type" size="small" effect="plain">
                {{ permTag(h.permission).label }}
              </el-tag>
            </div>
            <div class="hits__note">已按权限过滤 {{ filteredCount }} 篇（不进入模型上下文）</div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitCreate">保存绑定</el-button>
      </template>
    </el-dialog>

    <!-- 行级测试检索结果 -->
    <el-dialog v-model="searchDialog" title="测试检索结果" width="560px">
      <el-input v-model="searchQuery" style="margin-bottom: 12px">
        <template #append>
          <el-button :loading="searching" @click="runSearch(undefined)">检索</el-button>
        </template>
      </el-input>
      <div class="hits">
        <div v-for="h in hits" :key="h.url" class="hit">
          <a class="hit__title" :href="h.url" target="_blank" rel="noopener">
            {{ h.title }} · {{ h.section }}
          </a>
          <span class="hit__score">{{ h.score.toFixed(2) }}</span>
          <el-tag :type="permTag(h.permission).type" size="small" effect="plain">
            {{ permTag(h.permission).label }}
          </el-tag>
        </div>
        <div class="hits__note">已按权限过滤 {{ filteredCount }} 篇</div>
      </div>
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
.page__desc {
  margin: 4px 0 0;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}
.bar__label {
  color: var(--color-text-secondary);
  font-size: 13px;
}
.hits {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}
.hit {
  display: flex;
  align-items: center;
  gap: 10px;
}
.hit__title {
  flex: 1;
  color: var(--color-text);
  font-size: 13px;
}
.hit__score {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--color-text-tertiary);
}
.hits__note {
  margin-top: 4px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}
</style>
