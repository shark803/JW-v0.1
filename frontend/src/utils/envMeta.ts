import type { EnvLanguage, EnvStatus, ResourceSource, SecurityStatus } from '@/types'

type TagType = 'primary' | 'success' | 'warning' | 'danger' | 'info'

/** 环境包状态 → 标签 + 徽标色（PRD §8.4）。 */
export const envStatusMeta: Record<EnvStatus, { label: string; type: TagType }> = {
  available: { label: '可用', type: 'success' },
  verifying: { label: '校验中', type: 'warning' },
  disabled: { label: '已禁用', type: 'info' },
  error: { label: '异常', type: 'danger' },
}

export const securityStatusMeta: Record<SecurityStatus, { label: string; type: TagType }> = {
  unscanned: { label: '未扫描', type: 'info' },
  scanned: { label: '已扫描', type: 'success' },
  risky: { label: '存在风险', type: 'warning' },
  blocked: { label: '阻断', type: 'danger' },
}

export const envLanguageLabel: Record<EnvLanguage, string> = {
  java: 'Java',
  node: 'Node.js',
  python: 'Python',
  go: 'Go',
  dotnet: '.NET',
  cpp: 'C/C++',
  common: '通用工具',
}

export const resourceSourceLabel: Record<ResourceSource, string> = {
  image_registry: '内网镜像仓库',
  artifact_registry: '内网制品库',
  local_upload: '本地上传',
}

/** 安全校验项 → 中文（PRD §8.5）。 */
export const securityCheckLabel: Record<string, string> = {
  checksum: 'checksum',
  signed: '签名',
  image_scan: '镜像扫描',
  dep_scan: '依赖扫描',
}
