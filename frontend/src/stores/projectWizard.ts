import { defineStore } from 'pinia'
import { reactive, ref } from 'vue'
import type { ProjectWizardForm } from '@/views/projects/wizard/types'

/** 向导各步骤元信息（标题用于 el-steps）。 */
export const WIZARD_STEPS = [
  { title: '选择代码仓库', desc: '代码平台与仓库' },
  { title: '项目基础信息', desc: '名称 / 标识 / 负责人' },
  { title: '同步权限', desc: '继承仓库权限' },
  { title: '代码上下文索引', desc: '索引范围与规则' },
  { title: '文档知识库联动', desc: '绑定既有集合' },
  { title: 'AI 功能配置', desc: '能力与风险控制' },
  { title: 'Skill 选择与适配', desc: '最佳实践' },
  { title: '构建与沙箱', desc: '环境包与策略' },
  { title: '确认与启用', desc: '摘要与启用' },
] as const

function createDefaultForm(): ProjectWizardForm {
  return {
    codePlatform: 'gitlab',
    repoKeyword: '',
    selectedRepo: null,

    name: '',
    key: '',
    owner: '',
    team: '',
    description: '',
    grayScope: '',

    permissionSource: 'repo',
    syncMode: 'inherit',
    syncFrequencyHours: 6,

    indexBranches: ['main'],
    includeDirs: ['src', 'docs', 'config'],
    excludeDirs: ['target', 'dist', 'node_modules', '.git'],
    excludeFiles: ['*.lock', '*.min.js', '*.zip', '*.jar'],
    contextTypes: ['source', 'readme', 'api', 'test'],
    indexTypes: ['symbol', 'semantic', 'keyword'],
    secretScan: true,

    knowledgeConnector: '',
    collections: [],
    permissionMode: 'dual',
    topK: 8,
    rerank: true,
    codeDocWeight: 'balanced',

    features: {
      codeChat: true,
      codeExplain: true,
      codeGen: true,
      unitTest: true,
      bugFix: true,
      multiFileRefactor: false,
      createPR: true,
      docQa: false,
      skillTask: true,
    },
    riskControl: {
      planApprovalRequired: true,
      diffApprovalRequired: true,
      prApprovalRequired: true,
      allowAutoCi: false,
    },

    selectedSkills: [],
    testFramework: '',
    standardDocs: '',

    language: 'java',
    environmentId: '',
    dependencyCache: '',
    buildCommand: 'mvn -o clean package -DskipTests',
    testCommand: 'mvn -o test',
    lintCommand: 'mvn -o checkstyle:check',
    sandboxMode: 'light-container',
    allowPublicNetwork: false,
    allowInternalHosts: ['git.local', 'nexus.local', 'docs.local'],
    commandWhitelist: ['git', 'rg', 'find', 'mvn', 'gradle', 'npm', 'pnpm', 'pytest', 'go'],
    resources: { cpu: 4, memoryGb: 8, diskGb: 20, timeoutMinutes: 30 },

    enableMode: 'gray',
  }
}

/**
 * 新建项目向导状态：跨步骤共享同一份表单，避免逐层透传 props。
 * 进入向导时调用 reset() 重置。
 */
export const useProjectWizardStore = defineStore('projectWizard', () => {
  const currentStep = ref(0)
  const form = reactive<ProjectWizardForm>(createDefaultForm())

  function reset() {
    currentStep.value = 0
    Object.assign(form, createDefaultForm())
  }

  function next() {
    if (currentStep.value < WIZARD_STEPS.length - 1) currentStep.value += 1
  }

  function prev() {
    if (currentStep.value > 0) currentStep.value -= 1
  }

  return { currentStep, form, reset, next, prev }
})
