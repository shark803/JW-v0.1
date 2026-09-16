/**
 * 新建项目向导表单类型（PRD §6.3，九步）。
 * 仅本功能内使用，故就近定义，不放入全局 @/types。
 */

export interface RepoOption {
  name: string
  namespace: string
  defaultBranch: string
  permission: string
  visibility: string
  pathWithNamespace?: string
  httpUrl?: string
}

/** 步骤 6 AI 功能开关（PRD §6.3.4） */
export interface AiFeatureFlags {
  codeChat: boolean
  codeExplain: boolean
  codeGen: boolean
  unitTest: boolean
  bugFix: boolean
  multiFileRefactor: boolean
  createPR: boolean
  docQa: boolean
  skillTask: boolean
}

/** 步骤 6 风险控制 */
export interface RiskControl {
  planApprovalRequired: boolean
  diffApprovalRequired: boolean
  prApprovalRequired: boolean
  allowAutoCi: boolean
}

/** 步骤 8 沙箱资源限制（PRD §9.4） */
export interface SandboxResources {
  cpu: number
  memoryGb: number
  diskGb: number
  timeoutMinutes: number
}

export type EnableMode = 'enabled' | 'gray' | 'disabled'

export interface ProjectWizardForm {
  // 1. 选择代码仓库
  codePlatform: string
  repoKeyword: string
  selectedRepo: RepoOption | null

  // 2. 项目基础信息
  name: string
  key: string
  owner: string
  team: string
  description: string
  grayScope: string

  // 3. 同步权限
  permissionSource: string
  syncMode: string
  syncFrequencyHours: number

  // 4. 代码上下文索引
  indexBranches: string[]
  includeDirs: string[]
  excludeDirs: string[]
  excludeFiles: string[]
  contextTypes: string[]
  indexTypes: string[]
  secretScan: boolean

  // 5. 文档知识库联动
  knowledgeConnector: string
  collections: string[]
  permissionMode: string
  topK: number
  rerank: boolean
  codeDocWeight: string

  // 6. AI 功能配置
  features: AiFeatureFlags
  riskControl: RiskControl

  // 7. Skill 选择与适配
  selectedSkills: string[]
  testFramework: string
  standardDocs: string

  // 8. 构建与沙箱
  language: string
  environmentId: string
  dependencyCache: string
  buildCommand: string
  testCommand: string
  lintCommand: string
  sandboxMode: string
  allowPublicNetwork: boolean
  allowInternalHosts: string[]
  commandWhitelist: string[]
  resources: SandboxResources

  // 9. 确认与启用
  enableMode: EnableMode
}
