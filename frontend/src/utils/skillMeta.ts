import type { RiskLevel, SkillLifecycle, SkillSource } from '@/types'

type TagType = 'primary' | 'success' | 'warning' | 'danger' | 'info'

/** Skill 生命周期 → 标签 + 徽标色（PRD §16.4）。 */
export const skillStatusMeta: Record<SkillLifecycle, { label: string; type: TagType }> = {
  draft: { label: '草稿', type: 'info' },
  testing: { label: '测试中', type: 'warning' },
  published: { label: '已发布', type: 'success' },
  deprecated: { label: '已废弃', type: 'danger' },
  archived: { label: '已归档', type: 'info' },
}

export const skillSourceLabel: Record<SkillSource, string> = {
  builtin: '平台内置',
  internal_repo: '内网 Skill 仓库',
  offline_package: '离线包上传',
  manual: '手工创建',
}

export const skillRiskMeta: Record<RiskLevel, { label: string; type: TagType }> = {
  low: { label: '低', type: 'success' },
  mid: { label: '中', type: 'warning' },
  high: { label: '高', type: 'danger' },
}
