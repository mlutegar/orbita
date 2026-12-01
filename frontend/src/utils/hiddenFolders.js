// Pastas "de sistema" escondidas por padrão na tela Projetos (e na busca).
const SYSTEM_NAMES = new Set([
  'appdata', 'node_modules', 'library',
  '$recycle.bin', 'system volume information', 'application data',
  'local settings', 'ntuser.dat',
])

/** True se a pasta deve ficar oculta por padrão: começa com "." ou é de sistema. */
export function isHiddenFolder(folder) {
  if (!folder || folder.recent) return false   // recentes: o usuário já abriu
  if (typeof folder.hidden === 'boolean') return folder.hidden   // decidido no servidor
  const raw = String(folder.name || folder.path || '').replace(/[\\/]+$/, '')
  const name = raw.split(/[\\/]/).pop() || ''
  return name.startsWith('.') || SYSTEM_NAMES.has(name.toLowerCase())
}
