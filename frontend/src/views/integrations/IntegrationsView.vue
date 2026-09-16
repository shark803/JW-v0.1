<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { tokenApi } from '@/api/tokens'
import type { AccessToken } from '@/types'

const loading = ref(false)
const tokens = ref<AccessToken[]>([])

const dialog = ref(false)
const submitting = ref(false)
const form = reactive<{ name: string; owner: string }>({ name: '', owner: '' })

// 新建后一次性展示明文令牌
const createdDialog = ref(false)
const createdToken = ref('')

const mcpSnippet = `{
  "mcp": {
    "jingwei-fde": {
      "type": "local",
      "command": ["python", "/path/to/JW-v0.1/mcp_server/server.py"],
      "environment": {
        "JW_API_URL": "http://<平台地址>:8000/api/v1",
        "JW_TOKEN": "<在上方签发的访问令牌>"
      }
    }
  }
}`

const cliSnippet = `# 安装
pip install -e /path/to/JW-v0.1/cli

# 登录（使用上方签发的访问令牌）
aic login --token <访问令牌> --url http://<平台地址>:8000/api/v1

# 常用命令
aic project list
aic project use proj_001
aic ask "这个模块的幂等逻辑在哪里？"
aic task create -m "修复重复支付" --type bugfix --branch main
aic task status <任务ID>
aic task diff <任务ID>
aic task pr <任务ID>`

async function load() {
  loading.value = true
  try {
    tokens.value = await tokenApi.list()
  } catch {
    ElMessage.error('加载令牌失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  form.name = ''
  form.owner = ''
  dialog.value = true
}

async function submitCreate() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写令牌名称')
    return
  }
  submitting.value = true
  try {
    const created = await tokenApi.create({ name: form.name, owner: form.owner || undefined })
    createdToken.value = created.token
    dialog.value = false
    createdDialog.value = true
    await load()
  } catch {
    ElMessage.error('签发失败，请确认后端服务可用')
  } finally {
    submitting.value = false
  }
}

async function revoke(row: AccessToken) {
  try {
    await tokenApi.revoke(row.id)
    ElMessage.info('已吊销')
    await load()
  } catch {
    ElMessage.error('吊销失败')
  }
}

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    ElMessage.warning('复制失败，请手动选择')
  }
}

onMounted(load)
</script>

<template>
  <section class="page">
    <header class="page__header">
      <h1 class="page__title">集成接入</h1>
    </header>

    <!-- 访问令牌 -->
    <div class="panel">
      <div class="panel__head">
        <span class="panel__title">访问令牌（PAT）</span>
        <el-button type="primary" size="small" @click="openCreate">新建令牌</el-button>
      </div>
      <p class="panel__hint">
        OpenCode 与 CLI 通过访问令牌接入平台，所有操作携带身份、受项目策略约束并写入审计。
      </p>
      <el-table v-loading="loading" :data="tokens" size="small" style="width: 100%">
        <el-table-column prop="name" label="名称" min-width="140" />
        <el-table-column prop="owner" label="归属用户" width="120" />
        <el-table-column prop="id" label="令牌 ID" min-width="200" show-overflow-tooltip />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.revoked ? 'danger' : 'success'" size="small" effect="plain">
              {{ row.revoked ? '已吊销' : '有效' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="lastUsedAt" label="最近使用" min-width="180">
          <template #default="{ row }">{{ row.lastUsedAt ?? '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button v-if="!row.revoked" link type="danger" size="small" @click="revoke(row as AccessToken)">
              吊销
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- OpenCode 接入 -->
    <div class="panel">
      <div class="panel__head">
        <span class="panel__title">OpenCode 接入（MCP）</span>
        <el-button size="small" @click="copy(mcpSnippet)">复制配置</el-button>
      </div>
      <p class="panel__hint">
        OpenCode 自行下载安装，通过 MCP 适配器接入平台：选项目 / 提问 / 提交任务 / 看 Diff / 建 PR，
        全程受治理并以 source=opencode 记录审计。将下列配置写入 OpenCode 的 opencode.json。
      </p>
      <pre class="code"><code>{{ mcpSnippet }}</code></pre>
    </div>

    <!-- CLI 接入 -->
    <div class="panel">
      <div class="panel__head">
        <span class="panel__title">CLI 接入（aic）</span>
        <el-button size="small" @click="copy(cliSnippet)">复制命令</el-button>
      </div>
      <pre class="code"><code>{{ cliSnippet }}</code></pre>
    </div>

    <!-- 新建令牌对话框 -->
    <el-dialog v-model="dialog" title="新建访问令牌" width="460px">
      <el-form label-width="90px" label-position="right">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" placeholder="如 opencode-我的笔记本" />
        </el-form-item>
        <el-form-item label="归属用户">
          <el-input v-model="form.owner" placeholder="不填则归当前签发者（接入 SSO 后为登录用户）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitCreate">签发</el-button>
      </template>
    </el-dialog>

    <!-- 明文令牌仅展示一次 -->
    <el-dialog v-model="createdDialog" title="令牌已签发" width="560px">
      <el-alert type="warning" :closable="false" show-icon style="margin-bottom: 12px"
        title="请立即复制保存，关闭后将无法再次查看完整令牌。" />
      <div class="token-box">
        <code class="token">{{ createdToken }}</code>
      </div>
      <template #footer>
        <el-button type="primary" @click="copy(createdToken)">复制令牌</el-button>
        <el-button @click="createdDialog = false">完成</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.page__header {
  margin-bottom: 16px;
}
.page__title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 16px 18px;
  margin-bottom: 16px;
}
.panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}
.panel__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}
.panel__hint {
  margin: 0 0 12px;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.code {
  margin: 0;
  padding: 14px;
  background: var(--color-bg);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.6;
  white-space: pre-wrap;
  color: var(--color-text);
  overflow: auto;
}
.token-box {
  padding: 12px;
  background: var(--color-bg);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}
.token {
  font-family: var(--font-mono);
  font-size: 13px;
  word-break: break-all;
  color: var(--color-primary);
}
</style>
