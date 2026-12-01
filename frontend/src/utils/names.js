// Nomes longos de abas/projetos (P38): por padrão encurta mantendo começo e fim (via CSS,
// responsivo à largura); a opção "Quebrar nomes longos em 2 linhas" (Configurações > Aparência)
// troca o encurtamento por quebra de linha. Guardada em localStorage e aplicada como classe
// `names-wrap` no <html>.
export const WRAP_KEY = 'wrapNames'
// Quantos caracteres do FIM do nome ficam sempre visíveis ("…_iphone").
export const TAIL_CHARS = 7

export function splitName(text, tail = TAIL_CHARS) {
  const s = String(text ?? '')
  if (s.length <= tail + 6) return { head: s, tail: '' }
  return { head: s.slice(0, -tail), tail: s.slice(-tail) }
}

export function getWrapNames() {
  try { return localStorage.getItem(WRAP_KEY) === '1' } catch { return false }
}

export function applyWrapNames(on) {
  if (typeof document !== 'undefined') document.documentElement.classList.toggle('names-wrap', !!on)
}

export function setWrapNames(on) {
  try { localStorage.setItem(WRAP_KEY, on ? '1' : '0') } catch { /* sem storage */ }
  applyWrapNames(on)
}

applyWrapNames(getWrapNames())
