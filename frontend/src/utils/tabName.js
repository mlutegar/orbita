import { TAG_ICONS } from './iconMap.js'
// Lógica pura do modal de nome de aba (nova / duplicada / renomear) — sem React, testável.

export const NAME_MAX = 60
export const FALLBACK_MODEL_ID = 'claude-sonnet-5-5'
// Tags escolhidas no modal: o nome da aba guarda o emoji (compatibilidade); a interface mostra o ícone (TAG_ICONS).
export const NAME_EMOJIS = TAG_ICONS.map(t => t.emoji)
export const NAME_TEMPLATES = ['bug', 'feature', 'review', 'refactor', 'teste', 'hotfix']
// Largura em que o modal vira bottom sheet (mesmo breakpoint do useIsMobile).
export const SHEET_MAX_WIDTH = 899

export function baseName(p) {
  return (p || '').replace(/[\\/]+$/, '').split(/[\\/]/).pop() || p || ''
}

// Nome sugerido ao duplicar: "<nome original> (cópia)", respeitando o limite.
export function duplicateName(name) {
  const suffix = ' (cópia)'
  const base = (name || '').trim()
  if (!base) return ''
  return base.slice(0, NAME_MAX - suffix.length) + suffix
}

// 'sheet' (bottom sheet) em telas estreitas, 'dialog' (centralizado) no PC.
export function modalLayout(viewportWidth) {
  return viewportWidth <= SHEET_MAX_WIDTH ? 'sheet' : 'dialog'
}

// Modelo a pré-selecionar no modal: o da aba original (duplicar) se ainda existir
// na lista; senão o padrão do usuário; senão o fallback fixo.
export function pickInitialModel(preferredId, defaultId, modelList = []) {
  const has = id => !!id && (modelList.length === 0 || modelList.some(m => m.id === id))
  if (has(preferredId)) return preferredId
  if (has(defaultId)) return defaultId
  return FALLBACK_MODEL_ID
}

// Corpo do POST /api/open para uma aba nova ou duplicada.
export function buildOpenBody({ path, name, folderName, model, defaultModel, groupId, tag, remember }) {
  const body = { path }
  const l = (name || '').trim().slice(0, NAME_MAX)
  if (l && l !== folderName) body.label = l
  if (remember) body.remember = true
  // Só envia modelo se difere do padrão: sem `model` o servidor aplica o padrão do usuário.
  if (model && model !== defaultModel) body.model = model
  if (groupId) body.group_id = groupId
  if (tag) body.tag = tag
  return body
}
