<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { skillApi } from '@/api/skills'
import type { SkillDetail, SkillImport, SkillSummary } from '@/types'
import { skillRiskMeta, skillSourceLabel, skillStatusMeta } from '@/utils/skillMeta'

const loading = ref(false)
const skills = ref<SkillSummary[]>([])

const drawer = ref(false)
const detail = ref<SkillDetail | null>(null)

const dialog = ref(false)
const submitting = ref(false)

const sourceOptions = Object.entries(skillSourceLabel)
const riskOptions = Object.entries(skillRiskMeta)

function emptyForm(): SkillImport {
  return {
    name: '',
    type: 'coding-agent-skill',
    language: 'java',
    version: '',
    source: 'internal_repo',
    framework: '',
    description: '',
    requiredTools: ['git', 'rg'],
    risk: 'mid',
  }
}
const form = reactive<SkillImport>(emptyForm())

async function load() {
  loading.value = true
  try {
    skills.value = await skillApi.list()
  } catch {
    ElMessage.error('加载 Skill 列表失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

async function openDetail(row: SkillSummary) {
  try {
    detail.value = await skillApi.get(row.id)
    drawer.value = true
  } catch {
    ElMessage.error('加载详情失败')
  }
}

function openImport() {
  Object.assign(form, emptyForm())
  dialog.value = true
}

async function submitImport() {
  if (!form.name || !form.version || !form.language) {
    ElMessage.warning('请填写名称、语言与版本号')
    return
  }
  submitting.value = true
  try {
    const created = await skillApi.import({ ...form })
    ElMessage.success(`Skill「${created.name}:${created.version}」已导入，进入测试中`)
    dialog.value = false
    await load()
  } catch (e: unknown) {
    const status = (e as { response?: { status?: number } })?.response?.status
    ElMessage.error(status === 409 ? '同名同版本 Skill 已存在' : '导入失败，请确认后端服务可用')
  } finally {
    submitting.value = false
  }
}

async function publish(id: string) {
  try {
    detail.value = await skillApi.publish(id)
    ElMessage.success('已发布，可被项目绑定')
    await load()
  } catch {
    ElMessage.error('发布失败（仅草稿/测试中可发布）')
  }
}

async function deprecate(id: string) {
  try {
    await ElMessageBox.confirm('确认废弃该 Skill？已绑定项目默认不自动升级。', '废弃 Skill', {
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    detail.value = await skillApi.deprecate(id)
    ElMessage.info('已废弃')
    await load()
  } catch {
    ElMessage.error('操作失败')
  }
}

onMounted(load)
</script>

<template>
  <section class="page">
    <header class="page__header">
      <div>
        <h1 class="page__title">Skills</h1>
      </div>
      <el-button type="primary" @click="openImport">导入 Skill</el-button>
    </header>

    <el-table v-loading="loading" :data="skills" stripe style="width: 100%">
      <el-table-column prop="name" label="名称" min-width="200" />
      <el-table-column prop="language" label="语言" width="100" />
      <el-table-column prop="version" label="版本" width="100" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag :type="skillStatusMeta[row.status as keyof typeof skillStatusMeta].type" disable-transitions>
            {{ skillStatusMeta[row.status as keyof typeof skillStatusMeta].label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="风险" width="90">
        <template #default="{ row }">
          <el-tag :type="skillRiskMeta[row.risk as keyof typeof skillRiskMeta].type" effect="plain" disable-transitions>
            {{ skillRiskMeta[row.risk as keyof typeof skillRiskMeta].label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="usedByProjects" label="使用项目数" width="110" align="center" />
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openDetail(row as unknown as SkillSummary)">
            查看
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 导入 Skill 对话框（PRD §16.2） -->
    <el-dialog v-model="dialog" title="导入 Skill" width="560px">
      <el-alert
        type="info"
        :closable="false"
        show-icon
        style="margin-bottom: 14px"
        title="Skill 包必须来自内网已注册来源；导入后校验 manifest、版本、签名、依赖工具"
      />
      <el-form label-width="100px" label-position="right">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" placeholder="如 java-spring-bugfix" />
        </el-form-item>
        <el-form-item label="语言" required>
          <el-input v-model="form.language" placeholder="java / node / python / go / common" />
        </el-form-item>
        <el-form-item label="框架">
          <el-input v-model="form.framework" placeholder="如 spring-boot，可选" />
        </el-form-item>
        <el-form-item label="版本号" required>
          <el-input v-model="form.version" placeholder="语义化版本，如 1.0.0" />
        </el-form-item>
        <el-form-item label="来源">
          <el-select v-model="form.source" style="width: 100%">
            <el-option v-for="[v, l] in sourceOptions" :key="v" :label="l" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="风险等级">
          <el-radio-group v-model="form.risk">
            <el-radio v-for="[v, m] in riskOptions" :key="v" :value="v">{{ m.label }}</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="依赖工具">
          <el-select
            v-model="form.requiredTools"
            multiple
            filterable
            allow-create
            default-first-option
            style="width: 100%"
            placeholder="需在环境包/沙箱白名单内"
          />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="form.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitImport">导入并校验</el-button>
      </template>
    </el-dialog>

    <!-- Skill 详情抽屉 -->
    <el-drawer v-model="drawer" title="Skill 详情" size="480px">
      <div v-if="detail" class="detail">
        <div class="detail__head">
          <span class="detail__name">{{ detail.name }}</span>
          <el-tag :type="skillStatusMeta[detail.status].type" size="small">
            {{ skillStatusMeta[detail.status].label }}
          </el-tag>
        </div>

        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="类型">{{ detail.type }}</el-descriptions-item>
          <el-descriptions-item label="语言 / 框架">
            {{ detail.language }}{{ detail.framework ? ` / ${detail.framework}` : '' }}
          </el-descriptions-item>
          <el-descriptions-item label="版本">{{ detail.version }}</el-descriptions-item>
          <el-descriptions-item label="来源">{{ skillSourceLabel[detail.source] }}</el-descriptions-item>
          <el-descriptions-item label="说明">{{ detail.description || '—' }}</el-descriptions-item>
        </el-descriptions>

        <div class="block-title">依赖工具（需在白名单内）</div>
        <div class="tags">
          <el-tag v-for="t in detail.requiredTools" :key="t" effect="plain">{{ t }}</el-tag>
          <span v-if="!detail.requiredTools.length" class="muted">无</span>
        </div>

        <div class="block-title">上下文策略</div>
        <div class="tags">
          <el-tag v-for="c in detail.requiredContext" :key="c" type="primary" effect="plain">{{ c }}</el-tag>
          <span v-if="!detail.requiredContext.length" class="muted">无</span>
        </div>

        <div class="block-title">默认命令</div>
        <pre v-if="Object.keys(detail.defaultCommands).length" class="cmds"><code v-for="(v, k) in detail.defaultCommands" :key="k">{{ k }}: {{ v }}
</code></pre>
        <span v-else class="muted">无</span>

        <div class="block-title">输出契约</div>
        <div class="tags">
          <el-tag v-for="o in detail.outputContract" :key="o" type="success" effect="plain">{{ o }}</el-tag>
        </div>

        <div class="block-title">安全</div>
        <div class="tags">
          <el-tag :type="detail.security.allowNetwork ? 'danger' : 'success'" effect="plain">
            {{ detail.security.allowNetwork ? '允许网络' : '禁止网络' }}
          </el-tag>
          <el-tag :type="detail.security.requireHumanApproval ? 'warning' : 'info'" effect="plain">
            {{ detail.security.requireHumanApproval ? '需人工确认' : '无需确认' }}
          </el-tag>
        </div>

        <div class="actions">
          <el-button
            type="primary"
            :disabled="detail.status !== 'draft' && detail.status !== 'testing'"
            @click="publish(detail.id)"
          >
            发布
          </el-button>
          <el-button
            type="danger"
            plain
            :disabled="detail.status === 'deprecated' || detail.status === 'archived'"
            @click="deprecate(detail.id)"
          >
            废弃
          </el-button>
        </div>
      </div>
    </el-drawer>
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
.detail__head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.detail__name {
  font-size: 16px;
  font-weight: 600;
  font-family: var(--font-mono);
}
.block-title {
  margin: 18px 0 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
}
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.cmds {
  margin: 0;
  padding: 12px;
  background: var(--color-bg);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.7;
  white-space: pre-wrap;
  color: var(--color-text);
}
.muted {
  color: var(--color-text-tertiary);
  font-size: 13px;
}
.actions {
  display: flex;
  gap: 8px;
  margin-top: 24px;
}
</style>
