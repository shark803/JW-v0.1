import type { BindingStatus, CodeDocWeight, PermissionMode } from '@/types'

type TagType = 'primary' | 'success' | 'warning' | 'danger' | 'info'

/** 绑定状态 → 标签 + 徽标色（PRD §15.8）。 */
export const bindingStatusMeta: Record<BindingStatus, { label: string; type: TagType }> = {
  normal: { label: '正常', type: 'success' },
  unbound: { label: '未绑定', type: 'info' },
  connection_error: { label: '连接异常', type: 'danger' },
  permission_error: { label: '权限异常', type: 'warning' },
}

export const permissionModeLabel: Record<PermissionMode, string> = {
  inherit_kb: '继承知识库',
  inherit_project: '继承项目',
  dual: '双重校验',
}

export const codeDocWeightLabel: Record<CodeDocWeight, string> = {
  code: '偏代码',
  balanced: '均衡',
  doc: '偏文档',
}
