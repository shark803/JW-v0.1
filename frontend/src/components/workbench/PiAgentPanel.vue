<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { piApi } from '@/api/pi'
import type { PiWorkspace } from '@/types'

/**
 * Pi Agent 面板（嵌入统一开发工作区右栏）。
 * Pi 无 MCP / 无本地 serve：治理经 网关 models.json + .pi/AGENTS.md + Skills + aic CLI + JW-Task 提交约定；
 * 不提供内嵌会话，只生成受治理配置与引导。绑定任务时给出可复制的 JW-Task 标记。
 */
const props = defineProps<{ projectId: string; taskId?: string }>()

const ws = ref<PiWorkspace | null>(null)
const building = ref(false)
const activeSkill = ref(0)
const modelsText = computed(() => (ws.value ? JSON.stringify(ws.value.modelsJson, null, 2) : ''))
const taskTag = computed(() => (props.taskId ? `JW-Task: ${props.taskId}` : ''))

watch(
  () => props.projectId,
  () => {
    ws.value = null
  },
)

async function generate() {
  if (!props.projectId) return ElMessage.warning('请先选择项目')
  building.value = true
  try {
    ws.value = await piApi.buildWorkspace(props.projectId)
    activeSkill.value = 0
    ElMessage.success('已生成 Pi 受治理配置')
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
</script>

<template>
  <div class="pip">
    <el-alert
      type="warning" :closable="false" show-icon
      title="Pi 无 MCP / 无本地 serve：治理经 网关(models.json) + .pi/AGENTS.md + Skills + aic + JW-Task 约定；在终端运行，平台侧用 aic pi sync 同步会话。"
    />

    <div v-if="taskTag" class="pip__task">
      <span>关联任务，提交请带：</span>
      <code>{{ taskTag }}</code>
      <el-button link type="primary" size="small" @click="copy(taskTag, '任务标记')">复制</el-button>
    </div>

    <el-button type="primary" size="small" :loading="building" @click="generate">生成受治理配置</el-button>

    <template v-if="ws">
      <p class="hint">
        先安装 Pi，把下列文件写入对应位置；模型走网关，Skills 为项目预置最佳实践。
        <strong>令牌仅此次返回。</strong>
      </p>

      <div class="field">
        <div class="field__head"><span>安装 Pi</span>
          <el-button link type="primary" size="small" @click="copy(ws.installCommand, '安装命令')">复制</el-button>
        </div>
        <pre class="code code--one">{{ ws.installCommand }}</pre>
      </div>

      <div class="field">
        <div class="field__head"><span>模型配置 → <code>{{ ws.modelsPath }}</code></span>
          <el-button link type="primary" size="small" @click="copy(modelsText, 'models.json')">复制</el-button>
        </div>
        <pre class="code">{{ modelsText }}</pre>
      </div>

      <div class="field">
        <div class="field__head"><span>治理约定 → checkout 的 <code>.pi/AGENTS.md</code></span>
          <el-button link type="primary" size="small" @click="copy(ws.agentsMd, 'AGENTS.md')">复制</el-button>
        </div>
        <pre class="code">{{ ws.agentsMd }}</pre>
      </div>

      <div v-if="ws.skills.length" class="field">
        <div class="field__head"><span>项目 Skills（写入对应 .pi/skills/ 路径）</span></div>
        <el-tabs v-model="activeSkill" type="card" class="skill-tabs">
          <el-tab-pane v-for="(sk, i) in ws.skills" :key="sk.path" :label="sk.path.split('/')[2]" :name="i">
            <div class="field__head">
              <code class="skpath">{{ sk.path }}</code>
              <el-button link type="primary" size="small" @click="copy(sk.content, 'SKILL.md')">复制</el-button>
            </div>
            <pre class="code">{{ sk.content }}</pre>
          </el-tab-pane>
        </el-tabs>
      </div>

      <div class="field">
        <div class="field__head"><span>访问令牌（一次性；供 aic 治理动作）</span>
          <el-button link type="primary" size="small" @click="copy(ws.token, '令牌')">复制</el-button>
        </div>
        <pre class="code code--one">{{ ws.token }}</pre>
      </div>

      <div class="field">
        <div class="field__head"><span>启动（在 checkout 目录）</span>
          <el-button link type="primary" size="small" @click="copy(ws.launchHint, '启动命令')">复制</el-button>
        </div>
        <pre class="code code--one">{{ ws.launchHint }}</pre>
      </div>
    </template>
  </div>
</template>

<style scoped>
.pip { display: flex; flex-direction: column; gap: 10px; height: 100%; overflow: auto; padding: 10px; }
.pip__task { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--color-text-secondary); background: var(--color-primary-soft); padding: 6px 8px; border-radius: var(--radius-md); }
.pip__task code { font-family: var(--font-mono); color: var(--color-primary); }
.hint { margin: 4px 0 0; font-size: 12px; color: var(--color-text-secondary); line-height: 1.6; }
.field { margin-top: 8px; }
.field__head { display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: var(--color-text-secondary); margin-bottom: 4px; }
.field__head code, .skpath { font-family: var(--font-mono); color: var(--color-primary); }
.code { margin: 0; padding: 10px 12px; background: var(--color-bg); border: 1px solid var(--color-border); border-radius: var(--radius-md); font-family: var(--font-mono); font-size: 11.5px; line-height: 1.6; color: var(--color-text); white-space: pre-wrap; word-break: break-all; max-height: 240px; overflow: auto; }
.code--one { white-space: pre-wrap; }
.skill-tabs { margin-top: 4px; }
</style>
