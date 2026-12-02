// P45 — tipos de arquivo, tamanhos e caminhos (lógica pura, sem React).
// Espelha cw/projectfiles.py: o servidor é a fonte de verdade, mas a UI precisa classificar
// pelo nome antes de buscar os metadados (ícone da lista, miniatura, "Arquivos gerados").

const IMAGE = new Set(['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp', 'ico', 'avif'])
const VIDEO = new Set(['mp4', 'webm', 'mov', 'm4v', 'ogv'])
const AUDIO = new Set(['mp3', 'wav', 'ogg', 'oga', 'm4a', 'aac', 'flac'])
const MARKDOWN = new Set(['md', 'markdown', 'mdx'])
const CSV = new Set(['csv', 'tsv'])
const HTML = new Set(['html', 'htm'])
const OFFICE = new Set(['docx', 'doc', 'xlsx', 'xls', 'pptx', 'ppt', 'odt', 'ods'])
const ARCHIVE = new Set(['zip', 'gz', 'tar', 'tgz', '7z', 'rar', 'bz2', 'xz'])
const CODE = new Set([
  'py', 'js', 'jsx', 'ts', 'tsx', 'mjs', 'cjs', 'json', 'css', 'scss', 'less', 'yml', 'yaml', 'toml', 'ini', 'cfg',
  'sh', 'bash', 'zsh', 'bat', 'cmd', 'ps1', 'sql', 'xml', 'java', 'c', 'h', 'cpp', 'hpp', 'cs', 'go', 'rs', 'rb',
  'php', 'swift', 'kt', 'lua', 'r', 'vue', 'svelte', 'dockerfile', 'gitignore', 'env', 'lock', 'jsonl',
])
const TEXT = new Set(['txt', 'log', 'rst', 'text', 'out', 'conf', 'properties'])

export function baseName(p) {
  return String(p || '').replace(/\\/g, '/').replace(/\/+$/, '').split('/').pop() || ''
}

export function dirName(p) {
  const n = String(p || '').replace(/\\/g, '/').replace(/\/+$/, '')
  const i = n.lastIndexOf('/')
  return i < 0 ? '' : n.slice(0, i)
}

export function extOf(p) {
  const b = baseName(p)
  const i = b.lastIndexOf('.')
  return i <= 0 ? (i === 0 ? b.slice(1).toLowerCase() : '') : b.slice(i + 1).toLowerCase()
}

/** image | markdown | pdf | csv | html | video | audio | office | archive | code | text | other */
export function kindOf(name) {
  const e = extOf(name)
  const b = baseName(name).toLowerCase()
  if (IMAGE.has(e)) return 'image'
  if (MARKDOWN.has(e)) return 'markdown'
  if (e === 'pdf') return 'pdf'
  if (CSV.has(e)) return 'csv'
  if (HTML.has(e)) return 'html'
  if (VIDEO.has(e)) return 'video'
  if (AUDIO.has(e)) return 'audio'
  if (OFFICE.has(e)) return 'office'
  if (ARCHIVE.has(e)) return 'archive'
  if (CODE.has(e) || ['dockerfile', 'makefile', 'procfile', '.gitignore', '.env'].includes(b)) return 'code'
  if (TEXT.has(e)) return 'text'
  return 'other'
}

/** Nome do ícone (Icon.jsx) para cada tipo. */
export function iconForKind(kind, isDir = false) {
  if (isDir) return 'folder'
  switch (kind) {
    case 'image': return 'image'
    case 'archive': return 'archive'
    case 'code': return 'code'
    case 'markdown': case 'text': return 'note'
    case 'office': return 'package'
    case 'video': case 'audio': return 'play'
    default: return 'file'
  }
}

/** Linguagem do realce de sintaxe (Prism) a partir da extensão. */
export function langFor(name) {
  const e = extOf(name)
  const map = {
    py: 'python', js: 'javascript', mjs: 'javascript', cjs: 'javascript', jsx: 'jsx', ts: 'typescript', tsx: 'tsx',
    json: 'json', jsonl: 'json', css: 'css', scss: 'scss', less: 'less', html: 'markup', htm: 'markup', xml: 'markup',
    svg: 'markup', yml: 'yaml', yaml: 'yaml', toml: 'toml', ini: 'ini', cfg: 'ini', sh: 'bash', bash: 'bash', zsh: 'bash',
    bat: 'batch', cmd: 'batch', ps1: 'powershell', sql: 'sql', java: 'java', c: 'c', h: 'c', cpp: 'cpp', hpp: 'cpp',
    cs: 'csharp', go: 'go', rs: 'rust', rb: 'ruby', php: 'php', swift: 'swift', kt: 'kotlin', lua: 'lua', r: 'r',
    md: 'markdown', dockerfile: 'docker', vue: 'markup', svelte: 'markup',
  }
  return map[e] || (baseName(name).toLowerCase() === 'dockerfile' ? 'docker' : 'text')
}

export function humanSize(n) {
  if (n == null || isNaN(n)) return ''
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(n < 10240 ? 1 : 0)} KB`
  if (n < 1024 * 1024 * 1024) return `${(n / 1024 / 1024).toFixed(n < 10485760 ? 1 : 0)} MB`
  return `${(n / 1024 / 1024 / 1024).toFixed(1)} GB`
}

export function normPath(p) {
  return String(p || '').replace(/\\/g, '/').replace(/\/+$/, '')
}

/** Caminho absoluto dentro do projeto? Devolve o relativo, senão null. */
export function relativeTo(project, p) {
  const proj = normPath(project)
  const x = String(p || '').replace(/\\/g, '/')
  if (!proj) return null
  const lp = proj.toLowerCase()
  if (x.toLowerCase() === lp) return ''
  if (x.toLowerCase().startsWith(lp + '/')) return x.slice(proj.length + 1)
  return null
}

/** Relativo "limpo" (sem ./ e sem barra inicial); null se tiver ".." ou for absoluto. */
export function cleanRel(p) {
  const x = String(p || '').replace(/\\/g, '/').replace(/^\.\//, '')
  if (/^([A-Za-z]:)?\//.test(x)) return null
  if (x.split('/').includes('..')) return null
  return x.replace(/\/+/g, '/')
}

/** Relativo a partir de uma pasta base (para imagens/links dentro de um .md). */
export function joinRel(baseDir, rel) {
  const parts = (baseDir ? baseDir.split('/') : []).filter(Boolean)
  for (const seg of String(rel).replace(/\\/g, '/').split('/')) {
    if (seg === '' || seg === '.') continue
    if (seg === '..') { if (!parts.length) return null; parts.pop() } else parts.push(seg)
  }
  return parts.join('/')
}

export function detectDelim(text) {
  const head = text.slice(0, 2000).split('\n')[0] || ''
  const counts = { ',': 0, ';': 0, '\t': 0 }
  for (const ch of head) if (ch in counts) counts[ch]++
  return Object.entries(counts).sort((a, b) => b[1] - a[1])[0][0]
}

/** Parser CSV mínimo (aspas, vírgula/;/tab, quebras dentro de aspas). */
export function parseCsv(text, delim) {
  const d = delim || detectDelim(text)
  const rows = []
  let row = [], cur = '', q = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { cur += '"'; i++ } else q = false } else cur += c
    } else if (c === '"') q = true
    else if (c === d) { row.push(cur); cur = '' }
    else if (c === '\n') { row.push(cur.replace(/\r$/, '')); rows.push(row); row = []; cur = '' }
    else cur += c
  }
  if (cur !== '' || row.length) { row.push(cur.replace(/\r$/, '')); rows.push(row) }
  return rows
}

/** Identidade do projeto (caminho normalizado, sem caixa) — igual à de projectGroups.projectId. */
export function projectIdOf(path) {
  return String(path || '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
}
