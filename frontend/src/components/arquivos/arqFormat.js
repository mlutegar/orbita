// P10.1.42 — formatação e caminhos do modo Arquivos (lógica pura).
export function fmtDate(sec) {
  try { return new Date(sec * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '' }
}

/** Caminho completo no computador (usa o separador da própria raiz). */
export function absPath(root, rel) {
  const base = String(root?.path || '')
  if (!rel) return base
  const sep = base.includes('\\') ? '\\' : '/'
  return base.replace(/[\\/]+$/, '') + sep + String(rel).split('/').join(sep)
}
