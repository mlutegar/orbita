// P41 — mapa único emoji/glifo → nome de ícone (lucide). Usado pelo componente Icon,
// pelas tags de aba (compatibilidade com nomes antigos que têm emoji salvo) e pelo codemod.
// Glifos "fracos" (✓ ✕ ↑ ↓ ● ▶ ☰ …) só viram ícone quando são o ícone de um botão/estado.

export const EMOJI_ICON = {
  '⚙️': 'settings', '⚙': 'settings', '🎨': 'palette', '🧠': 'brain', '🗂️': 'layers', '🗂': 'layers',
  '📁': 'folder', '📂': 'folder-open', '🔄': 'refresh', '↻': 'refresh', '↺': 'refresh', '🔔': 'bell',
  '💾': 'drive', '🩺': 'stethoscope', '👤': 'user', '👥': 'users', '📱': 'phone', '📲': 'phone',
  '☰': 'menu', '☀️': 'sun', '☀': 'sun', '🌙': 'moon', '🏭': 'factory', '💬': 'chat', '🗨️': 'chat', '🗨': 'chat',
  '🔑': 'key', '🗝️': 'key', '🗝': 'key', '🚪': 'logout', '📴': 'offline', '🌐': 'globe', '🔌': 'plug',
  '💻': 'laptop', '🖥️': 'monitor', '🖥': 'monitor', '✏️': 'edit', '✏': 'edit', '✎': 'edit', '✍️': 'edit',
  '🗑️': 'trash', '🗑': 'trash', '🧹': 'eraser', '📋': 'copy', '📌': 'pin', '🏷️': 'tag', '🏷': 'tag',
  '📤': 'upload', '📥': 'download', '⬇️': 'download', '⬇': 'download', '📎': 'clip', '🔍': 'search', '🔎': 'search',
  '🔗': 'link', '🎤': 'mic', '🔀': 'shuffle', '↩': 'undo', '↗': 'external', '▶': 'play', '⭐': 'star-fill', '☆': 'star',
  '👁️': 'eye', '👁': 'eye', '🙈': 'eye-off', '➕': 'plus', '✕': 'x', '✗': 'fail', '❌': 'error', '✓': 'check', '✔': 'check',
  '✅': 'done', '⚠️': 'warn', '⚠': 'warn', '⛔': 'blocked', '❓': 'help', '☑': 'checked', '☐': 'unchecked',
  '↑': 'arrow-up', '↓': 'arrow-down', '←': 'arrow-left', '👈': 'arrow-left', '📜': 'scroll', '📚': 'library',
  '🕑': 'clock', '🕒': 'clock', '🕰️': 'clock', '🕰': 'clock', '📄': 'file', '📝': 'note', '🖼️': 'image', '🖼': 'image',
  '🗜️': 'archive', '🗜': 'archive', '📦': 'package', '🔖': 'bookmark', '🎯': 'target', '🤖': 'bot', '💰': 'coins',
  '📊': 'chart', '⚡': 'zap', '✦': 'sparkles', '🔒': 'lock', '🐌': 'snail', '🛑': 'stop', '🏁': 'flag', '🎉': 'party',
  '💡': 'idea', '🔧': 'wrench', '👻': 'ghost', '🔼': 'chevron-up', '🗄️': 'database', '🗄': 'database',
  '●': 'dot', '🟢': 'dot-ok', '🔴': 'dot-err', '⚪': 'dot-idle', '⏳': 'working', '⌛': 'working',
  '▲': 'chevron-up', '▴': 'chevron-up', '▼': 'chevron-down', '▾': 'chevron-down', '⌄': 'chevron-down', '▸': 'chevron-right',
  '■': 'stop-sq', '⏹️': 'stop-sq', '⏹': 'stop-sq', '⏸': 'pause', '⏭': 'skip', '⏱': 'timer', '⏻': 'power', '⎘': 'copy', '⎈': 'code',
  '◆': 'diamond', '◉': 'circle-dot', '✈️': 'send', '🆕': 'sparkles', '↵': 'enter',
  'ℹ️': 'info', 'ℹ': 'info', '🐛': 'bug', '✨': 'sparkles', '🚀': 'rocket', '🧪': 'flask', '🔥': 'flame', '⚖️': 'scale',
}

// Glifos que são texto comum em muitas frases: só viram ícone no início/sozinhos.
export const WEAK_GLYPHS = new Set(['✓', '✔', '✗', '✕', '●', '▶', '☰', '☑', '☐', '☆', '↩', '↗', '↻', '↺', '✎', '✦', '⬇', '↑', '↓', '←', '⚠', '⚙', '☀', '✏', '▲', '▴', '▼', '▾', '⌄', '▸', '■', '⏹', '⏸', '⏭', '⏱', '⏻', '⎘', '⎈', '◆', '◉', '↵'])

// Tags que o usuário escolhe no modal de nome (chave → emoji gravado no nome da aba).
export const TAG_ICONS = [
  { key: 'bug', emoji: '🐛', label: 'Bug' },
  { key: 'sparkles', emoji: '✨', label: 'Novidade' },
  { key: 'wrench', emoji: '🔧', label: 'Ajuste' },
  { key: 'note', emoji: '📝', label: 'Notas' },
  { key: 'rocket', emoji: '🚀', label: 'Lançamento' },
  { key: 'search', emoji: '🔍', label: 'Investigar' },
  { key: 'flask', emoji: '🧪', label: 'Teste' },
  { key: 'flame', emoji: '🔥', label: 'Urgente' },
]

export function iconNameFor(emoji) {
  return EMOJI_ICON[emoji] || EMOJI_ICON[String(emoji || '').replace(/️/g, '')] || null
}

// Separa o emoji inicial de um nome de aba antigo ("🐛 login quebrado") → { icon, rest }.
export function splitLeadingTag(name) {
  const s = String(name || '')
  for (const t of TAG_ICONS) {
    if (s.startsWith(t.emoji)) return { icon: t.key, rest: s.slice(t.emoji.length).replace(/^️?\s*/, '') }
  }
  const m = s.match(/^(\p{Extended_Pictographic}️?)\s*/u)
  if (m) {
    const n = iconNameFor(m[1])
    if (n) return { icon: n, rest: s.slice(m[0].length) }
  }
  return { icon: null, rest: s }
}
