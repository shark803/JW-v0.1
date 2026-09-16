<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { settingsApi } from '@/api/settings'
import type { SystemSettings } from '@/types'

const loading = ref(false)
const saving = ref(false)
const activeTab = ref('sso')
const data = ref<SystemSettings | null>(null)

const testing = ref(false)
const testResult = ref('')
const testOk = ref(false)

const gwTesting = ref(false)
const gwResult = ref('')
const gwOk = ref(false)

async function load() {
  loading.value = true
  try {
    data.value = await settingsApi.get()
  } catch {
    ElMessage.error('加载系统设置失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

async function save() {
  if (!data.value) return
  saving.value = true
  try {
    data.value = await settingsApi.update(data.value)
    ElMessage.success('系统设置已保存')
  } catch {
    ElMessage.error('保存失败，请确认后端服务可用')
  } finally {
    saving.value = false
  }
}

async function testCodePlatform() {
  testing.value = true
  testResult.value = ''
  try {
    const r = await settingsApi.testCodePlatform()
    testOk.value = true
    testResult.value = `连接成功：GitLab ${r.version}（用户 ${r.user}）`
  } catch (e: unknown) {
    testOk.value = false
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    testResult.value = `连接失败：${detail ?? '请先保存令牌后再测试'}`
  } finally {
    testing.value = false
  }
}

async function testGateway() {
  gwTesting.value = true
  gwResult.value = ''
  try {
    const r = await settingsApi.testModelGateway()
    gwOk.value = true
    gwResult.value = `连接成功：${r.protocol} · ${r.model} · 回复「${r.reply}」`
  } catch (e: unknown) {
    gwOk.value = false
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    gwResult.value = `连接失败：${detail ?? '请先保存网关地址与 API Key 后再测试'}`
  } finally {
    gwTesting.value = false
  }
}

onMounted(load)
</script>

<template>
  <section v-loading="loading" class="page">
    <header class="page__header">
      <div>
        <h1 class="page__title">系统设置</h1>
      </div>
      <el-button type="primary" :loading="saving" :disabled="!data" @click="save">保存设置</el-button>
    </header>

    <el-tabs v-if="data" v-model="activeTab" class="tabs">
      <!-- SSO -->
      <el-tab-pane label="SSO 登录" name="sso">
        <el-form label-width="120px" label-position="right" style="max-width: 560px">
          <el-form-item label="启用 SSO">
            <el-switch v-model="data.sso.enabled" />
          </el-form-item>
          <el-form-item label="协议">
            <el-select v-model="data.sso.protocol" style="width: 200px">
              <el-option label="OIDC" value="oidc" />
              <el-option label="LDAP" value="ldap" />
              <el-option label="SAML" value="saml" />
            </el-select>
          </el-form-item>
          <el-form-item label="Issuer URL">
            <el-input v-model="data.sso.issuerUrl" />
          </el-form-item>
          <el-form-item label="Client ID">
            <el-input v-model="data.sso.clientId" />
          </el-form-item>
          <el-form-item label="Authorize 端点">
            <el-input v-model="data.sso.authorizeEndpoint" placeholder="留空则按 issuer 推导" />
          </el-form-item>
          <el-form-item label="Token 端点">
            <el-input v-model="data.sso.tokenEndpoint" placeholder="留空则按 issuer 推导" />
          </el-form-item>
          <el-form-item label="UserInfo 端点">
            <el-input v-model="data.sso.userinfoEndpoint" placeholder="留空则按 issuer 推导" />
          </el-form-item>
          <el-form-item label="Scopes">
            <el-input v-model="data.sso.scopes" placeholder="openid profile email" />
          </el-form-item>
          <el-alert
            type="info"
            :closable="false"
            show-icon
            title="Client Secret 与回调地址在后端环境变量配置（OIDC_CLIENT_SECRET / OIDC_REDIRECT_URI）"
          />
        </el-form>
      </el-tab-pane>

      <!-- 代码平台 -->
      <el-tab-pane label="代码平台连接器" name="code">
        <el-form label-width="120px" label-position="right" style="max-width: 560px">
          <el-form-item label="代码平台">
            <el-select v-model="data.codePlatform.platform" style="width: 200px">
              <el-option label="GitLab" value="gitlab" />
              <el-option label="Gitea" value="gitea" />
              <el-option label="Bitbucket" value="bitbucket" />
              <el-option label="SVN" value="svn" />
            </el-select>
          </el-form-item>
          <el-form-item label="平台地址">
            <el-input v-model="data.codePlatform.baseUrl" placeholder="如 http://localhost:8929" />
          </el-form-item>
          <el-form-item label="访问令牌">
            <el-input
              v-model="data.codePlatform.token"
              type="password"
              show-password
              :placeholder="data.codePlatform.tokenConfigured ? '已配置（留空则保持不变）' : '粘贴 GitLab 访问令牌'"
            />
            <span class="hint">令牌加密存储，保存后不回显；留空表示保持原令牌</span>
          </el-form-item>
          <el-form-item label="连接测试">
            <el-button :loading="testing" @click="testCodePlatform">测试连接</el-button>
            <span v-if="testResult" class="hint" :style="{ color: testOk ? 'var(--color-success)' : 'var(--color-danger)' }">
              {{ testResult }}
            </span>
          </el-form-item>
          <el-form-item label="Webhook">
            <el-switch v-model="data.codePlatform.webhookEnabled" />
          </el-form-item>
        </el-form>
      </el-tab-pane>

      <!-- 模型网关 -->
      <el-tab-pane label="模型网关引用" name="gateway">
        <el-form label-width="120px" label-position="right" style="max-width: 560px">
          <el-form-item label="网关地址">
            <el-input v-model="data.modelGateway.baseUrl" placeholder="如 https://gateway.local 或含 /v1" />
          </el-form-item>
          <el-form-item label="协议">
            <el-select v-model="data.modelGateway.protocol" style="width: 220px">
              <el-option label="OpenAI 兼容" value="openai" />
              <el-option label="Anthropic 兼容" value="anthropic" />
            </el-select>
          </el-form-item>
          <el-form-item label="API Key">
            <el-input
              v-model="data.modelGateway.apiKey"
              type="password"
              show-password
              :placeholder="data.modelGateway.keyConfigured ? '已配置（留空则保持不变）' : '粘贴网关 API Key'"
            />
            <span class="hint">密钥加密存储，保存后不回显；留空表示保持原密钥</span>
          </el-form-item>
          <el-form-item label="Chat 模型">
            <el-input v-model="data.modelGateway.chatModel" placeholder="如 gpt-4o-mini / claude-haiku-4-5-20251001" />
          </el-form-item>
          <el-form-item label="Embedding 模型">
            <el-input v-model="data.modelGateway.embeddingModel" />
          </el-form-item>
          <el-form-item label="启用 Rerank">
            <el-switch v-model="data.modelGateway.rerankEnabled" />
          </el-form-item>
          <el-form-item label="连接测试">
            <el-button :loading="gwTesting" @click="testGateway">测试连接</el-button>
            <span v-if="gwResult" class="hint" :style="{ color: gwOk ? 'var(--color-success)' : 'var(--color-danger)' }">
              {{ gwResult }}
            </span>
          </el-form-item>
        </el-form>
      </el-tab-pane>

      <!-- 制品库 -->
      <el-tab-pane label="制品库连接器" name="artifact">
        <el-form label-width="120px" label-position="right" style="max-width: 560px">
          <el-form-item label="镜像仓库">
            <el-input v-model="data.artifactRegistry.imageRegistry" />
          </el-form-item>
          <el-form-item label="制品库">
            <el-input v-model="data.artifactRegistry.artifactRegistry" />
          </el-form-item>
          <el-form-item label="内网白名单">
            <el-select
              v-model="data.artifactRegistry.allowHosts"
              multiple
              filterable
              allow-create
              default-first-option
              style="width: 100%"
            />
          </el-form-item>
        </el-form>
      </el-tab-pane>

      <!-- 平台参数 -->
      <el-tab-pane label="平台参数" name="platform">
        <el-form label-width="160px" label-position="right" style="max-width: 600px">
          <el-form-item label="平台名称">
            <el-input v-model="data.platform.platformName" style="max-width: 320px" />
          </el-form-item>
          <el-form-item label="审计日志保留(天)">
            <el-input-number v-model="data.platform.auditRetentionDays" :min="7" :max="365" />
          </el-form-item>
          <el-form-item label="默认沙箱超时(分)">
            <el-input-number v-model="data.platform.defaultSandboxTimeoutMinutes" :min="5" :max="240" />
          </el-form-item>
          <el-form-item label="允许公网访问">
            <el-switch v-model="data.platform.allowPublicNetwork" />
            <span class="hint">内网场景默认禁止；开启需谨慎</span>
          </el-form-item>
        </el-form>
      </el-tab-pane>
    </el-tabs>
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
.tabs {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 8px 20px 20px;
}
.hint {
  margin-left: 10px;
  color: var(--color-text-tertiary);
  font-size: 12px;
}
</style>
