<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { environmentApi } from '@/api/environments'
import type {
  BuildEnvironmentCreate,
  BuildEnvironmentDetail,
  BuildEnvironmentSummary,
  EnvLanguage,
  ResourceSource,
} from '@/types'
import {
  envLanguageLabel,
  envStatusMeta,
  resourceSourceLabel,
  securityCheckLabel,
  securityStatusMeta,
} from '@/utils/envMeta'

const loading = ref(false)
const envs = ref<BuildEnvironmentSummary[]>([])

// 详情抽屉
const drawer = ref(false)
const detail = ref<BuildEnvironmentDetail | null>(null)

// 注册对话框
const dialog = ref(false)
const submitting = ref(false)
const languageOptions = Object.entries(envLanguageLabel) as [EnvLanguage, string][]
const sourceOptions = Object.entries(resourceSourceLabel) as [ResourceSource, string][]
const checkOptions = Object.entries(securityCheckLabel)

function emptyForm(): BuildEnvironmentCreate {
  return {
    name: '',
    language: 'java',
    version: '',
    source: 'image_registry',
    image: '',
    digest: '',
    cachePath: '',
    commands: { build: '', test: '', lint: '' },
    checks: ['checksum'],
  }
}
const form = reactive<BuildEnvironmentCreate>(emptyForm())

async function load() {
  loading.value = true
  try {
    envs.value = await environmentApi.list()
  } catch {
    ElMessage.error('加载环境包失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

async function openDetail(row: BuildEnvironmentSummary) {
  try {
    detail.value = await environmentApi.get(row.id)
    drawer.value = true
  } catch {
    ElMessage.error('加载详情失败')
  }
}

async function verify(row: BuildEnvironmentSummary) {
  try {
    await environmentApi.verify(row.id)
    ElMessage.success(`「${row.name}」校验通过`)
    await load()
  } catch {
    ElMessage.error('校验失败')
  }
}

function openRegister() {
  Object.assign(form, emptyForm())
  dialog.value = true
}

async function submitRegister() {
  if (!form.name || !form.version) {
    ElMessage.warning('请填写环境包名称与版本号')
    return
  }
  submitting.value = true
  try {
    const created = await environmentApi.register({ ...form })
    ElMessage.success(`环境包「${created.name}:${created.version}」已注册，待校验`)
    dialog.value = false
    await load()
  } catch (e: unknown) {
    const status = (e as { response?: { status?: number } })?.response?.status
    ElMessage.error(status === 409 ? '同名同版本环境包已存在' : '注册失败，请确认后端服务可用')
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="page">
    <header class="page__header">
      <div>
        <h1 class="page__title">环境包</h1>
      </div>
      <el-button type="primary" @click="openRegister">注册环境包</el-button>
    </header>

    <el-table v-loading="loading" :data="envs" stripe style="width: 100%">
      <el-table-column prop="name" label="名称" min-width="180" />
      <el-table-column label="类型" width="110">
        <template #default="{ row }">{{ envLanguageLabel[row.language as EnvLanguage] }}</template>
      </el-table-column>
      <el-table-column prop="version" label="版本" width="100" />
      <el-table-column prop="size" label="大小" width="100" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="envStatusMeta[row.status as keyof typeof envStatusMeta].type" disable-transitions>
            {{ envStatusMeta[row.status as keyof typeof envStatusMeta].label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="安全状态" width="110">
        <template #default="{ row }">
          <el-tag
            :type="securityStatusMeta[row.securityStatus as keyof typeof securityStatusMeta].type"
            effect="plain"
            disable-transitions
          >
            {{ securityStatusMeta[row.securityStatus as keyof typeof securityStatusMeta].label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="usedByProjects" label="使用项目数" width="110" align="center" />
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openDetail(row as unknown as BuildEnvironmentSummary)">查看</el-button>
          <el-button
            link
            type="primary"
            size="small"
            :disabled="row.status === 'available'"
            @click="verify(row as unknown as BuildEnvironmentSummary)"
          >
            校验
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 注册环境包对话框（PRD §8.5 / §17.5） -->
    <el-dialog v-model="dialog" title="注册环境包" width="560px">
      <el-form label-width="100px" label-position="right">
        <el-form-item label="环境包名称" required>
          <el-input v-model="form.name" placeholder="建议含语言和主要工具，如 java-maven-jdk17" />
        </el-form-item>
        <el-form-item label="环境包类型">
          <el-select v-model="form.language" style="width: 100%">
            <el-option v-for="[v, l] in languageOptions" :key="v" :label="l" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="版本号" required>
          <el-input v-model="form.version" placeholder="语义化或日期版本，如 1.3.2" />
        </el-form-item>
        <el-form-item label="资源来源">
          <el-radio-group v-model="form.source">
            <el-radio v-for="[v, l] in sourceOptions" :key="v" :value="v">{{ l }}</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="镜像地址">
          <el-input v-model="form.image" placeholder="harbor.local/devai/java-maven:jdk17" />
        </el-form-item>
        <el-form-item label="镜像摘要">
          <el-input v-model="form.digest" placeholder="sha256:... 防止镜像漂移" />
        </el-form-item>
        <el-form-item label="依赖缓存">
          <el-input v-model="form.cachePath" placeholder="artifact://devai/maven-cache/2026.06" />
        </el-form-item>
        <el-form-item label="安全校验">
          <el-checkbox-group v-model="form.checks">
            <el-checkbox v-for="[v, l] in checkOptions" :key="v" :value="v">{{ l }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitRegister">注册</el-button>
      </template>
    </el-dialog>

    <!-- 环境包详情抽屉 -->
    <el-drawer v-model="drawer" title="环境包详情" size="460px">
      <div v-if="detail" class="detail">
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="名称">{{ detail.name }}</el-descriptions-item>
          <el-descriptions-item label="类型">{{ envLanguageLabel[detail.language] }}</el-descriptions-item>
          <el-descriptions-item label="版本">{{ detail.version }}</el-descriptions-item>
          <el-descriptions-item label="资源来源">{{ resourceSourceLabel[detail.source] }}</el-descriptions-item>
          <el-descriptions-item label="镜像">{{ detail.image }}</el-descriptions-item>
          <el-descriptions-item label="镜像摘要">{{ detail.digest }}</el-descriptions-item>
          <el-descriptions-item label="依赖缓存">{{ detail.cachePath }}</el-descriptions-item>
        </el-descriptions>

        <div class="block-title">运行时 / 工具链</div>
        <div class="tags">
          <el-tag v-for="(v, k) in detail.runtime" :key="'r' + k" type="primary" effect="plain">
            {{ k }} {{ v }}
          </el-tag>
          <el-tag v-for="(v, k) in detail.tools" :key="'t' + k" effect="plain">{{ k }} {{ v }}</el-tag>
        </div>

        <div class="block-title">默认命令模板</div>
        <pre class="cmds"><code>build: {{ detail.commands.build || '—' }}
test:  {{ detail.commands.test || '—' }}
lint:  {{ detail.commands.lint || '—' }}</code></pre>

        <div class="block-title">安全校验</div>
        <div class="tags">
          <el-tag v-for="c in detail.checks" :key="c" type="success" effect="plain">
            {{ securityCheckLabel[c] ?? c }}
          </el-tag>
          <span v-if="!detail.checks.length" class="muted">未配置</span>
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
</style>
