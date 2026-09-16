<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { auditApi } from '@/api/audit'
import type { AuditEvent, RiskLevel } from '@/types'
import { riskMeta } from '@/utils/taskMeta'

const loading = ref(false)
const events = ref<AuditEvent[]>([])
const total = ref(0)

const filter = reactive<{ project: string; risk: RiskLevel | ''; source: string; keyword: string }>({
  project: '',
  risk: '',
  source: '',
  keyword: '',
})

const riskOptions: { label: string; value: RiskLevel }[] = [
  { label: '低', value: 'low' },
  { label: '中', value: 'mid' },
  { label: '高', value: 'high' },
]

const sourceOptions = [
  { label: 'Web', value: 'web' },
  { label: 'OpenCode', value: 'opencode' },
  { label: 'CLI', value: 'cli' },
]
const sourceLabel: Record<string, string> = { web: 'Web', opencode: 'OpenCode', cli: 'CLI', ide: 'IDE' }

async function load() {
  loading.value = true
  try {
    const resp = await auditApi.events({
      project: filter.project || undefined,
      risk: filter.risk || undefined,
      source: filter.source || undefined,
      keyword: filter.keyword || undefined,
    })
    events.value = resp.items
    total.value = resp.total
  } catch {
    ElMessage.error('加载审计事件失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

function reset() {
  filter.project = ''
  filter.risk = ''
  filter.source = ''
  filter.keyword = ''
  load()
}

onMounted(load)
</script>

<template>
  <section class="page">
    <header class="page__header">
      <h1 class="page__title">审计与风控</h1>
    </header>

    <div class="filters">
      <el-input v-model="filter.project" placeholder="项目" clearable style="width: 180px" @keyup.enter="load" />
      <el-select v-model="filter.risk" placeholder="风险等级" clearable style="width: 140px">
        <el-option v-for="r in riskOptions" :key="r.value" :label="r.label" :value="r.value" />
      </el-select>
      <el-select v-model="filter.source" placeholder="来源" clearable style="width: 140px">
        <el-option v-for="s in sourceOptions" :key="s.value" :label="s.label" :value="s.value" />
      </el-select>
      <el-input
        v-model="filter.keyword"
        placeholder="事件 / 详情关键词"
        clearable
        style="width: 220px"
        @keyup.enter="load"
      />
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="reset">重置</el-button>
      <span class="total">共 {{ total }} 条</span>
    </div>

    <el-table v-loading="loading" :data="events" stripe style="width: 100%">
      <el-table-column prop="time" label="时间" width="200" />
      <el-table-column prop="user" label="用户" width="110" />
      <el-table-column label="来源" width="100">
        <template #default="{ row }">
          <el-tag
            :type="row.source === 'web' ? 'info' : 'primary'"
            effect="plain"
            disable-transitions
          >
            {{ sourceLabel[row.source] ?? row.source }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="project" label="项目" min-width="150" />
      <el-table-column prop="eventType" label="事件类型" min-width="150" />
      <el-table-column label="风险" width="90">
        <template #default="{ row }">
          <el-tag :type="riskMeta[row.risk as keyof typeof riskMeta].type" effect="plain" disable-transitions>
            {{ riskMeta[row.risk as keyof typeof riskMeta].label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="detail" label="详情" min-width="240" show-overflow-tooltip />
    </el-table>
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
.page__desc {
  margin: 4px 0 0;
  color: var(--color-text-secondary);
  font-size: 13px;
}
.filters {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}
.total {
  margin-left: auto;
  color: var(--color-text-tertiary);
  font-size: 13px;
}
</style>
