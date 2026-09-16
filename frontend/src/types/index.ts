/**
 * 全局类型定义（与后端 Pydantic schema 对应，见 backend/app/schemas/）。
 * 仅放置跨视图复用的核心实体；页面局部类型就近定义。
 */

export type ProjectStatus = 'disabled' | 'gray' | 'enabled' | 'stopped'

export interface Project {
  id: string
  name: string
  repoUrl: string
  defaultBranch: string
  owner: string
  team?: string
  status: ProjectStatus
  environmentId?: string | null
  sandboxPolicyId?: string | null
  skillIds?: string[]
  createdAt: string
}

/** Agent 任务状态机（PRD §10.3） */
export type AgentTaskStatus =
  // 协调模式（client-side，状态镜像 GitLab）
  | 'Open'
  | 'InProgress'
  | 'InReview'
  | 'Merged'
  | 'Closed'
  // 托管执行模式（平台容器）
  | 'Created'
  | 'ContextRetrieving'
  | 'Planning'
  | 'WaitingForPlanApproval'
  | 'SandboxPreparing'
  | 'Editing'
  | 'Testing'
  | 'Fixing'
  | 'DiffGenerated'
  | 'WaitingForUserConfirmation'
  | 'PRCreated'
  | 'PatchDownloaded'
  | 'Rejected'
  | 'Failed'

/** 任务模式：协调（client-side，默认）/ 托管执行（平台容器） */
export type TaskMode = 'coordination' | 'hosted'

export interface AgentTaskSummary {
  id: string
  projectId: string
  projectName: string
  type: string
  mode: TaskMode
  creator: string
  branch: string
  status: AgentTaskStatus
  environmentId: string
  createdAt: string
  /** 列表接口按当前用户角色计算的「待处理」标记（详情接口不含） */
  actionable?: boolean
}

export interface AgentTaskCreate {
  projectId: string
  type: string
  mode?: TaskMode
  branch: string
  description: string
}

export type PlanStatus = 'pending' | 'approved' | 'rejected'
export type ChangeType = 'added' | 'modified' | 'deleted'
export type RiskLevel = 'low' | 'mid' | 'high'

export interface ExecutionPlan {
  status: PlanStatus
  steps: string[]
}

export interface LogEntry {
  time: string
  stage: string
  message: string
  exitCode?: number | null
}

export interface ChangedFile {
  path: string
  changeType: ChangeType
  summary: string
  risk: RiskLevel
  diff: string
}

export interface TestResult {
  command: string
  status: string
  durationMs: number
  total: number
  failed: number
}

export interface PullRequest {
  created: boolean
  branch: string
  title: string
  description: string
  reviewer: string
  targetBranch: string
  url?: string | null
}

export interface AuditEntry {
  time: string
  user: string
  event: string
  risk: RiskLevel
}

export interface AgentTaskDetail extends AgentTaskSummary {
  description: string
  sandboxPolicyId: string
  issueRef?: string | null
  constraints?: string | null
  plan: ExecutionPlan
  logs: LogEntry[]
  changedFiles: ChangedFile[]
  testResults: TestResult[]
  pr: PullRequest
  audit: AuditEntry[]
}

/** 任务 work 分支对应的真实 GitLab MR 状态（实时拉取） */
export interface MergeRequestInfo {
  exists: boolean
  iid?: number | null
  state: string // opened | merged | closed | none
  webUrl?: string | null
  title: string
  sourceBranch: string
  targetBranch: string
  mergeStatus?: string | null
  approvals?: string | null
  pipelineStatus?: string | null
  pipelineUrl?: string | null
}

/** 任务实时 GitLab 状态（协调模式据此镜像） */
export interface TaskGitLabState {
  workBranch: string
  targetBranch: string
  branchExists: boolean
  ahead: number
  behind: number
  commitCount: number
  mr: MergeRequestInfo
  pipelineStatus?: string | null
  pipelineUrl?: string | null
  derivedStatus: AgentTaskStatus
  changedFiles: ChangedFile[]
}

/* ---- 开发者工作台（PRD §7.1） ---- */

export interface WorkbenchAskRequest {
  projectId: string
  branch: string
  taskType: string
  question: string
  contextSources: string[]
  collections: string[]
  currentFile?: { path: string; content: string }
}

export interface CodeCitation {
  path: string
  lineStart: number
  lineEnd: number
  reason: string
  permission: 'allowed' | 'filtered'
}

export interface DocCitation {
  title: string
  section: string
  url: string
  updatedAt: string
}

export interface RelatedFile {
  path: string
  lineRange: string
  reason: string
  permission: 'allowed' | 'filtered'
}

export interface WorkbenchAskResponse {
  answer: string
  codeCitations: CodeCitation[]
  docCitations: DocCitation[]
  relatedFiles: RelatedFile[]
  via: 'gateway' | 'demo'
  model: string
  notice: string
}

/* ---- OpenCode 工作区（M1 · client-side 联动） ---- */

export interface OpenCodeWorkspace {
  projectId: string
  projectName: string
  repoUrl: string
  config: Record<string, unknown>
  launchCommand: string
  token: string
  defaultServeUrl: string
  platformOrigin: string
  model: string
}

export interface PiSkillFile {
  path: string
  content: string
}

export interface PiWorkspace {
  projectId: string
  projectName: string
  repoUrl: string
  installCommand: string
  modelsPath: string
  modelsJson: Record<string, unknown>
  agentsMd: string
  skills: PiSkillFile[]
  model: string
  token: string
  apiUrl: string
  launchHint: string
}

export interface OpenCodeSession {
  id: string
  title: string
  projectID?: string
  location?: { directory?: string }
  time?: { created?: number; updated?: number }
}

/** /api/session/{id}/message 返回的消息项：user（.text）或 assistant（.content[] 承载文本/工具/推理）。 */
export interface OpenCodeContentPart {
  type: string
  text?: string
  name?: string
}

export interface OpenCodeLogItem {
  type: string
  id: string
  text?: string
  content?: OpenCodeContentPart[]
  name?: string
  role?: string
  command?: string
  finish?: string
  time?: { created?: number; completed?: number }
  error?: unknown
}

/** 平台侧镜像的、跨入口（VSCode/CLI/Web）已同步的 OpenCode 会话（集中管理）。 */
export interface OpenCodeSyncedSession {
  id: string
  title: string
  source: string
  user: string
  projectId: string | null
  projectName: string | null
  taskId: string | null
  directory: string
  model: string
  messageCount: number
  createdAt: string | null
  updatedAt: string | null
  lastActivityAt: string | null
}

export interface OpenCodeSyncedMessage {
  role: string
  text: string
  tools: string[]
  createdAt: string | null
}

export interface OpenCodeSyncedSessionDetail extends OpenCodeSyncedSession {
  messages: OpenCodeSyncedMessage[]
}

/* ---- 仓库文件浏览/编辑（Web IDE） ---- */

export interface RepoNode {
  type: 'tree' | 'blob'
  name: string
  path: string
}

export interface RepoFile {
  path: string
  ref: string
  size: number
  content: string
  editable: boolean
  blobId: string
}

export interface RepoCommitResult {
  id: string
  webUrl: string
  branch: string
}

export interface RepoCommit {
  id: string
  title: string
  author: string
  authoredAt: string
  webUrl: string
}

/* ---- 环境包中心（PRD §8 / §12.3） ---- */

export type EnvLanguage = 'java' | 'node' | 'python' | 'go' | 'dotnet' | 'cpp' | 'common'
export type EnvStatus = 'available' | 'verifying' | 'disabled' | 'error'
export type SecurityStatus = 'unscanned' | 'scanned' | 'risky' | 'blocked'
export type ResourceSource = 'image_registry' | 'artifact_registry' | 'local_upload'

export interface BuildEnvironmentSummary {
  id: string
  name: string
  language: EnvLanguage
  version: string
  size: string
  status: EnvStatus
  securityStatus: SecurityStatus
  usedByProjects: number
}

export interface EnvCommands {
  build: string
  test: string
  lint: string
}

export interface BuildEnvironmentDetail extends BuildEnvironmentSummary {
  source: ResourceSource
  image: string
  digest: string
  cachePath: string
  runtime: Record<string, string>
  tools: Record<string, string>
  commands: EnvCommands
  checks: string[]
  createdAt: string
}

export interface BuildEnvironmentCreate {
  name: string
  language: EnvLanguage
  version: string
  source: ResourceSource
  image: string
  digest: string
  cachePath: string
  commands: EnvCommands
  checks: string[]
}

/* ---- 沙箱策略（PRD §9 / §12.4） ---- */

export type SandboxMode = 'light_container' | 'local_isolated' | 'k8s_job' | 'micro_vm' | 'aio_sandbox'

export interface NetworkPolicy {
  publicAccess: boolean
  allowInternalHosts: string[]
}

export interface FilesystemPolicy {
  repoReadonly: boolean
  workspaceWritable: boolean
}

export interface ResourceLimits {
  cpu: number
  memoryGb: number
  diskGb: number
  timeoutMinutes: number
}

export interface ApprovalPolicy {
  plan: boolean
  nonWhitelistCommand: boolean
  largeChange: boolean
  createPr: boolean
  maxChangedFiles: number
}

export interface SandboxPolicySummary {
  id: string
  name: string
  mode: SandboxMode
  publicAccess: boolean
  commandCount: number
  usedByProjects: number
}

export interface SandboxPolicyDetail extends SandboxPolicySummary {
  network: NetworkPolicy
  filesystem: FilesystemPolicy
  resources: ResourceLimits
  approval: ApprovalPolicy
  commandWhitelist: string[]
  logRetention: string
}

export interface SandboxPolicyCreate {
  name: string
  mode: SandboxMode
  network: NetworkPolicy
  filesystem: FilesystemPolicy
  resources: ResourceLimits
  approval: ApprovalPolicy
  commandWhitelist: string[]
}

/* ---- Skills 中心（PRD §16） ---- */

export type SkillLifecycle = 'draft' | 'testing' | 'published' | 'deprecated' | 'archived'
export type SkillSource = 'builtin' | 'internal_repo' | 'offline_package' | 'manual'

export interface SkillSummary {
  id: string
  name: string
  type: string
  language: string
  version: string
  status: SkillLifecycle
  risk: RiskLevel
  usedByProjects: number
}

export interface SkillSecurity {
  allowNetwork: boolean
  requireHumanApproval: boolean
}

export interface SkillDetail extends SkillSummary {
  source: SkillSource
  framework: string
  description: string
  requiredTools: string[]
  requiredContext: string[]
  defaultCommands: Record<string, string>
  outputContract: string[]
  security: SkillSecurity
  createdAt: string
}

export interface SkillImport {
  name: string
  type: string
  language: string
  version: string
  source: SkillSource
  framework: string
  description: string
  requiredTools: string[]
  risk: RiskLevel
}

/* ---- 知识库联动（PRD §15 / §12.6） ---- */

export type BindingStatus = 'normal' | 'unbound' | 'connection_error' | 'permission_error'
export type PermissionMode = 'inherit_kb' | 'inherit_project' | 'dual'
export type CodeDocWeight = 'code' | 'balanced' | 'doc'

export interface Connector {
  id: string
  name: string
  type: string
  available: boolean
}

export interface Collection {
  id: string
  name: string
  connectorId: string
  docCount: number
}

export interface RetrievalStrategy {
  topK: number
  rerank: boolean
  codeDocWeight: CodeDocWeight
  expiredDocHandling: string
}

export interface CitationStrategy {
  showTitle: boolean
  showSection: boolean
  showUpdatedAt: boolean
}

export interface KnowledgeBindingSummary {
  id: string
  projectId: string
  connectorName: string
  collectionName: string
  permissionMode: PermissionMode
  status: BindingStatus
  lastVerifiedAt?: string | null
}

export interface KnowledgeBindingDetail extends KnowledgeBindingSummary {
  connectorId: string
  collectionId: string
  retrieval: RetrievalStrategy
  citation: CitationStrategy
}

export interface KnowledgeBindingCreate {
  projectId: string
  connectorId: string
  collectionId: string
  permissionMode: PermissionMode
  retrieval: RetrievalStrategy
  citation: CitationStrategy
}

export interface SearchHit {
  title: string
  section: string
  url: string
  updatedAt: string
  score: number
  permission: 'allowed' | 'filtered'
}

export interface TestSearchResponse {
  hits: SearchHit[]
  filteredCount: number
}

/* ---- 首页工作台概览（PRD §6.1） ---- */

export interface OverviewCounts {
  myProjects: number
  aiTasks: number
  pendingApprovals: number
  abnormalProjects: number
}

export interface RecentProject {
  id: string
  name: string
  aiStatus: string
  indexStatus: string
  sandboxStatus: string
}

export interface HomeAlert {
  level: 'info' | 'warning' | 'danger'
  title: string
  action: string
  link: string
}

export interface OverviewResponse {
  counts: OverviewCounts
  recentProjects: RecentProject[]
  myTasks: AgentTaskSummary[]
  alerts: HomeAlert[]
}

/* ---- 审计与统计（PRD §11） ---- */

export interface AuditEvent {
  id: string
  time: string
  user: string
  project: string
  eventType: string
  risk: RiskLevel
  detail: string
  source: string
}

export interface AuditPage {
  total: number
  items: AuditEvent[]
}

export interface MetricCard {
  key: string
  label: string
  value: string
}

export interface NamedValue {
  name: string
  value: number
}

export interface MetricsResponse {
  platform: MetricCard[]
  effect: MetricCard[]
  security: MetricCard[]
  failureReasons: NamedValue[]
  envUsage: NamedValue[]
}

/* ---- 系统设置（PRD §5.1） ---- */

export interface SsoSettings {
  protocol: string
  issuerUrl: string
  clientId: string
  enabled: boolean
  authorizeEndpoint: string
  tokenEndpoint: string
  userinfoEndpoint: string
  scopes: string
}

export interface CodePlatformConnector {
  platform: string
  baseUrl: string
  token: string
  tokenConfigured: boolean
  webhookEnabled: boolean
}

export interface ModelGatewayRef {
  baseUrl: string
  protocol: string
  chatModel: string
  embeddingModel: string
  apiKey: string
  keyConfigured: boolean
  rerankEnabled: boolean
}

export interface ArtifactRegistryConnector {
  imageRegistry: string
  artifactRegistry: string
  allowHosts: string[]
}

export interface PlatformParams {
  platformName: string
  auditRetentionDays: number
  defaultSandboxTimeoutMinutes: number
  allowPublicNetwork: boolean
}

export interface SystemSettings {
  sso: SsoSettings
  codePlatform: CodePlatformConnector
  modelGateway: ModelGatewayRef
  artifactRegistry: ArtifactRegistryConnector
  platform: PlatformParams
}

/* ---- 集成接入 / 访问令牌（PAT） ---- */

export interface AccessToken {
  id: string
  name: string
  owner: string
  scopes: string[]
  createdAt: string
  lastUsedAt?: string | null
  revoked: boolean
}

export interface AccessTokenCreate {
  name: string
  owner?: string
  scopes?: string[]
}

export interface AccessTokenCreated extends AccessToken {
  token: string
}

/* ---- 用户与登录（PRD §3.1） ---- */

export type Role =
  | 'system_admin'
  | 'project_admin'
  | 'developer'
  | 'reviewer'
  | 'auditor'
  | 'viewer'

export interface User {
  id: string
  username: string
  displayName: string
  role: Role
  disabled: boolean
}

export interface LoginRequest {
  username: string
  password: string
}

export interface LoginResponse {
  token: string
  user: User
}

export interface UserCreate {
  username: string
  displayName: string
  role: Role
  password: string
}

export interface UserUpdate {
  displayName?: string
  role?: Role
  disabled?: boolean
}
