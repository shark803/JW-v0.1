import type { AgentTaskStatus, ChangeType, PlanStatus, RiskLevel, TaskMode } from '@/types'

type TagType = 'primary' | 'success' | 'warning' | 'danger' | 'info'

/** Agent 任务状态 → 中文标签 + 徽标色（PRD §10.3）。 */
export const taskStatusMeta: Record<AgentTaskStatus, { label: string; type: TagType }> = {
  // 协调模式（状态镜像 GitLab）
  Open: { label: '待开工', type: 'info' },
  InProgress: { label: '进行中', type: 'primary' },
  InReview: { label: '评审中', type: 'warning' },
  Merged: { label: '已合并', type: 'success' },
  Closed: { label: '已关闭', type: 'info' },
  // 托管执行模式
  Created: { label: '已创建', type: 'info' },
  ContextRetrieving: { label: '检索上下文', type: 'info' },
  Planning: { label: '规划中', type: 'info' },
  WaitingForPlanApproval: { label: '待批准计划', type: 'warning' },
  SandboxPreparing: { label: '沙箱准备中', type: 'primary' },
  Editing: { label: '修改中', type: 'primary' },
  Testing: { label: '测试中', type: 'primary' },
  Fixing: { label: '修复中', type: 'warning' },
  DiffGenerated: { label: '已生成 Diff', type: 'success' },
  WaitingForUserConfirmation: { label: '待确认', type: 'warning' },
  PRCreated: { label: '已创建 PR', type: 'success' },
  PatchDownloaded: { label: '已下载 Patch', type: 'success' },
  Rejected: { label: '已拒绝', type: 'danger' },
  Failed: { label: '失败', type: 'danger' },
}

/** 任务模式 → 中文标签 + 徽标色。 */
export const taskModeMeta: Record<TaskMode, { label: string; type: TagType }> = {
  coordination: { label: '协调', type: 'info' },
  hosted: { label: '平台执行', type: 'warning' },
}

export const riskMeta: Record<RiskLevel, { label: string; type: TagType }> = {
  low: { label: '低', type: 'success' },
  mid: { label: '中', type: 'warning' },
  high: { label: '高', type: 'danger' },
}

export const changeTypeMeta: Record<ChangeType, { label: string; symbol: string; color: string }> = {
  added: { label: '新增', symbol: '+', color: 'var(--color-success)' },
  modified: { label: '修改', symbol: '~', color: 'var(--color-warning)' },
  deleted: { label: '删除', symbol: '-', color: 'var(--color-danger)' },
}

export const planStatusMeta: Record<PlanStatus, { label: string; type: TagType }> = {
  pending: { label: '待审批', type: 'warning' },
  approved: { label: '已批准', type: 'success' },
  rejected: { label: '已拒绝', type: 'danger' },
}

/** 任务类型 → 中文（PRD §7.2）。 */
export const taskTypeLabel: Record<string, string> = {
  bugfix: 'Bug 修复',
  unittest: '单测生成',
  refactor: '重构',
  ci_fix: 'CI 失败分析',
  review: '代码 Review',
}
