<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { statsApi } from '@/api/stats'
import type { MetricsResponse, NamedValue } from '@/types'

const loading = ref(false)
const data = ref<MetricsResponse | null>(null)

function maxOf(list: NamedValue[]): number {
  return list.reduce((m, x) => Math.max(m, x.value), 1)
}
const failureMax = computed(() => (data.value ? maxOf(data.value.failureReasons) : 1))
const envMax = computed(() => (data.value ? maxOf(data.value.envUsage) : 1))

async function load() {
  loading.value = true
  try {
    data.value = await statsApi.metrics()
  } catch {
    ElMessage.error('加载统计指标失败，请确认后端服务已启动')
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <section v-loading="loading" class="stats">
    <h1 class="stats__title">统计分析</h1>

    <template v-if="data">
      <div class="section-title">平台级</div>
      <div class="cards">
        <div v-for="m in data.platform" :key="m.key" class="card">
          <span class="card__value">{{ m.value }}</span>
          <span class="card__label">{{ m.label }}</span>
        </div>
      </div>

      <div class="section-title">效果评估</div>
      <div class="cards">
        <div v-for="m in data.effect" :key="m.key" class="card">
          <span class="card__value card__value--green">{{ m.value }}</span>
          <span class="card__label">{{ m.label }}</span>
        </div>
      </div>

      <div class="section-title">安全评估</div>
      <div class="cards">
        <div v-for="m in data.security" :key="m.key" class="card">
          <span class="card__value card__value--red">{{ m.value }}</span>
          <span class="card__label">{{ m.label }}</span>
        </div>
      </div>

      <div class="grid">
        <div class="panel">
          <div class="panel__title">失败原因分布</div>
          <div class="bars">
            <div v-for="r in data.failureReasons" :key="r.name" class="bar-row">
              <span class="bar-row__name">{{ r.name }}</span>
              <div class="bar-track">
                <div class="bar-fill bar-fill--warn" :style="{ width: (r.value / failureMax) * 100 + '%' }" />
              </div>
              <span class="bar-row__value">{{ r.value }}</span>
            </div>
          </div>
        </div>

        <div class="panel">
          <div class="panel__title">环境包使用分布</div>
          <div class="bars">
            <div v-for="e in data.envUsage" :key="e.name" class="bar-row">
              <span class="bar-row__name">{{ e.name }}</span>
              <div class="bar-track">
                <div class="bar-fill" :style="{ width: (e.value / envMax) * 100 + '%' }" />
              </div>
              <span class="bar-row__value">{{ e.value }}</span>
            </div>
          </div>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.stats__title {
  margin: 0 0 16px;
  font-size: 20px;
  font-weight: 600;
}
.section-title {
  margin: 18px 0 10px;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 14px;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
}
.card__value {
  font-size: 26px;
  font-weight: 700;
  color: var(--color-primary);
  line-height: 1;
}
.card__value--green {
  color: var(--color-success);
}
.card__value--red {
  color: var(--color-danger);
}
.card__label {
  font-size: 13px;
  color: var(--color-text-secondary);
}
.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-top: 18px;
}
.panel {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  padding: 18px;
}
.panel__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
  margin-bottom: 14px;
}
.bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.bar-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.bar-row__name {
  width: 160px;
  flex-shrink: 0;
  font-size: 13px;
  color: var(--color-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.bar-track {
  flex: 1;
  height: 10px;
  background: var(--color-bg);
  border-radius: 999px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  background: var(--color-primary);
  border-radius: 999px;
}
.bar-fill--warn {
  background: var(--color-warning);
}
.bar-row__value {
  width: 32px;
  text-align: right;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--color-text-tertiary);
}
</style>
