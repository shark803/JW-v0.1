<script setup lang="ts">
import { onMounted, computed, ref } from 'vue'
import { useProjectWizardStore } from '@/stores/projectWizard'
import { settingsApi } from '@/api/settings'
import type { RepoOption } from '@/views/projects/wizard/types'

const store = useProjectWizardStore()

const platforms = [
  { label: 'GitLab', value: 'gitlab' },
  { label: 'Gitea', value: 'gitea' },
  { label: 'Bitbucket', value: 'bitbucket' },
  { label: 'SVN', value: 'svn' },
]

const results = ref<RepoOption[]>([])
const loading = ref(false)
const error = ref('')
const gitlabBaseUrl = ref('')

/** 配置的 GitLab 新建仓库页地址（折中：跳 GitLab 建仓，平台不越界不需建仓权限）。 */
const newRepoUrl = computed(() =>
  gitlabBaseUrl.value ? `${gitlabBaseUrl.value.replace(/\/+$/, '')}/projects/new` : '',
)

async function loadBaseUrl() {
  try {
    const s = await settingsApi.get()
    gitlabBaseUrl.value = s.codePlatform?.baseUrl ?? ''
  } catch {
    gitlabBaseUrl.value = ''
  }
}

async function search() {
  if (store.form.codePlatform !== 'gitlab') {
    results.value = []
    error.value = '当前仅 GitLab 已接入真实检索；其他平台待接入。'
    return
  }
  loading.value = true
  error.value = ''
  try {
    const repos = await settingsApi.listCodePlatformRepos(store.form.repoKeyword.trim())
    results.value = repos.map((r) => ({
      name: r.name,
      namespace: r.namespace,
      defaultBranch: r.defaultBranch,
      permission: r.permission,
      visibility: r.visibility,
      pathWithNamespace: r.pathWithNamespace,
      httpUrl: r.httpUrl,
    }))
    if (!results.value.length) error.value = '未检索到仓库（确认已在系统设置配置 GitLab 且令牌有权限）。'
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    error.value = `检索失败：${detail ?? '请先在系统设置配置并测试 GitLab 连接'}`
    results.value = []
  } finally {
    loading.value = false
  }
}

function pick(repo: RepoOption) {
  store.form.selectedRepo = repo
  // 选中仓库后回填默认分支与建议项目名
  store.form.name ||= repo.name
  store.form.key ||= repo.name
}

onMounted(() => {
  loadBaseUrl()
  search()
})
</script>

<template>
  <el-form label-width="96px" label-position="right">
    <el-form-item label="代码平台">
      <el-select v-model="store.form.codePlatform" style="width: 220px" @change="search">
        <el-option v-for="p in platforms" :key="p.value" :label="p.label" :value="p.value" />
      </el-select>
    </el-form-item>
    <el-form-item label="仓库搜索">
      <el-input
        v-model="store.form.repoKeyword"
        placeholder="按仓库名搜索（回车检索配置的 GitLab）"
        style="max-width: 360px"
        clearable
        @keyup.enter="search"
      >
        <template #append>
          <el-button :loading="loading" @click="search">搜索</el-button>
        </template>
      </el-input>
    </el-form-item>
    <el-form-item v-if="store.form.codePlatform === 'gitlab'" label=" ">
      <span class="new-repo-hint">
        仓库不存在？
        <el-link v-if="newRepoUrl" type="primary" :href="newRepoUrl" target="_blank" rel="noopener">
          去 GitLab 新建
        </el-link>
        <span v-else>请先在系统设置配置 GitLab</span>
        ，建好后点「搜索」刷新即可选择。
      </span>
    </el-form-item>
  </el-form>

  <el-alert v-if="error" :title="error" type="warning" :closable="false" show-icon style="margin: 8px 0" />

  <el-table
    v-loading="loading"
    :data="results"
    highlight-current-row
    style="width: 100%; margin-top: 8px"
    @current-change="(row: RepoOption | null) => row && pick(row)"
  >
    <el-table-column prop="name" label="仓库名" min-width="160" />
    <el-table-column prop="namespace" label="命名空间" width="140" />
    <el-table-column prop="defaultBranch" label="默认分支" width="120" />
    <el-table-column prop="permission" label="当前权限" width="120" />
    <el-table-column prop="visibility" label="可见性" width="100" />
    <el-table-column label="" width="80">
      <template #default="{ row }">
        <el-tag v-if="store.form.selectedRepo?.name === row.name" type="success" size="small">
          已选
        </el-tag>
      </template>
    </el-table-column>
  </el-table>

  <el-alert
    v-if="store.form.selectedRepo"
    type="info"
    :closable="false"
    show-icon
    style="margin-top: 12px"
    :title="`已选择：${store.form.selectedRepo.pathWithNamespace || `${store.form.selectedRepo.namespace}/${store.form.selectedRepo.name}`}（${store.form.selectedRepo.permission}）`"
  />
</template>

<style scoped>
.new-repo-hint {
  font-size: 12.5px;
  color: var(--color-text-tertiary);
}
</style>

