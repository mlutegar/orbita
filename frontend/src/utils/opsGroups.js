// P59 — agrupa as operações do chat (ferramentas, saídas, tarefas em segundo plano)
// entre duas mensagens de texto em UMA linha recolhida. Puro (testável em Node).
import { firstLine, truncate, formatElapsed } from './bgTasks.js'

export const OPS_MODES = ['collapsed', 'expanded', 'hidden']
export const OPS_MODE_LABEL = { collapsed: 'Recolhido', expanded: 'Expandido', hidden: 'Oculto' }
export const SUMMARY_MAX = 80

// "⏳ Tarefa em segundo plano iniciada: X" / "✅ Tarefa em segundo plano concluída: X (código 0)"
const BG_RE = /Tarefa em segundo plano (iniciada|conclu[ií]da|falhou|parada|rodando):\s*([\s\S]*?)(?:\s*\(código (-?\d+)\))?\s*$/i

/** Lê um item `sys` de tarefa em segundo plano. null se não for um. */
export function parseBgSys(item) {
  if (!item || item.type !== 'sys') return null
  const m = BG_RE.exec(item.text || '')
  if (!m && !item.bg_event) return null
  const word = (m ? m[1] : '').toLowerCase()
  const kind = item.bg_event ? item.bg_event : (word === 'iniciada' ? 'start' : 'end')
  let status = item.bg_status || null
  if (!status && kind === 'end') {
    status = word.startsWith('conclu') ? 'completed' : word === 'parada' ? 'stopped' : 'failed'
  }
  const exit = m && m[3] != null ? Number(m[3]) : (item.exit_code ?? null)
  // concluída com código != 0 é falha
  if (kind === 'end' && status === 'completed' && exit != null && exit !== 0) status = 'failed'
  return { kind, desc: m ? m[2].trim() : '', status, exit, taskId: item.task_id || null }
}

/** Resumo de uma linha (descrição ou 1ª linha, sem heredoc), até `max` caracteres. */
export function oneLine(s, max = SUMMARY_MAX) {
  return truncate(firstLine(s) || String(s || '').trim(), max)
}

function bgLabel(cmdOrDesc, desc) {
  const multi = /[\r\n]|<<-?\s*['"]?\w/.test(cmdOrDesc || '')
  return oneLine(multi && desc && !/[\r\n]/.test(desc) ? desc : (cmdOrDesc || desc), SUMMARY_MAX)
}

const isOpItem = it => it.type === 'tool' || it.type === 'result_out' || it.type === 'bg_process'

/**
 * Transforma `items` em blocos: { type:'single'|'agent_block'|'ops', ... }.
 * `bgTasks` (da aba) dá comando completo, horários e estado ao vivo. `busy`: aba trabalhando.
 */
export function buildBlocks(items, bgTasks = [], busy = false) {
  // 1) casa início e fim da mesma tarefa (por id; senão pela descrição, em ordem)
  const parsed = items.map(parseBgSys)
  const endOf = new Map()      // índice do início -> índice do fim
  const consumed = new Set()   // fins que viraram parte do início
  const openStarts = []
  parsed.forEach((p, i) => {
    if (!p) return
    if (p.kind === 'start') { openStarts.push(i); return }
    const at = openStarts.findIndex(si => !endOf.has(si) &&
      ((p.taskId && parsed[si].taskId === p.taskId) || (!p.taskId || !parsed[si].taskId) && parsed[si].desc === p.desc))
    if (at >= 0) { endOf.set(openStarts[at], i); consumed.add(i); openStarts.splice(at, 1) }
  })
  const used = new Set()
  const live = t => (bgTasks || []).find(x => !used.has(x.id) &&
    ((t.taskId && x.id === t.taskId) || (!t.taskId && x.description === t.desc)))

  const blocks = []
  let run = null
  let prevType = null
  const flush = () => { run = null }
  const push = (entry, index, id) => {
    if (!run) { run = { type: 'ops', anchor: id || `i${index}`, startIndex: index, entries: [] }; blocks.push(run) }
    run.entries.push({ ...entry, index, key: id || `i${index}` })
  }

  items.forEach((item, i) => {
    if (item.type === 'agent_block') { flush(); blocks.push({ type: 'agent_block', item, index: i }); prevType = 'agent_block'; return }
    const p = parsed[i]
    if (p && consumed.has(i)) return // fim já mostrado na linha do início
    if (p || isOpItem(item)) {
      prevType = 'op'
      if (item.type === 'tool') {
        push({ kind: 'tool', name: item.name || 'Ferramenta', summary: item.summary || '', item, output: null, failed: false }, i, item.id)
      } else if (item.type === 'result_out') {
        const last = run && run.entries[run.entries.length - 1]
        const failed = !!item.is_error
        if (last && last.kind === 'tool' && last.output == null) { last.output = item.text || ''; last.failed = failed }
        else push({ kind: 'tool', name: 'Saída', summary: '', item, output: item.text || '', failed }, i, item.id)
      } else if (item.type === 'bg_process') {
        push({ kind: 'proc', cmd: item.cmd || '', status: item.resolved ? 'completed' : 'running', item }, i, item.id)
      } else {
        const m = live(p)
        if (m) used.add(m.id)
        const endIdx = endOf.get(i)
        const end = endIdx != null ? parsed[endIdx] : (p.kind === 'end' ? p : null)
        const endItem = endIdx != null ? items[endIdx] : (p.kind === 'end' ? item : null)
        let status = end ? end.status : (m ? m.status : (busy ? 'running' : 'lost'))
        let exit = end ? end.exit : (m ? m.exit_code ?? null : null)
        if (m && m.status !== 'running' && !end) { status = m.status; exit = m.exit_code ?? null }
        if (status === 'completed' && exit != null && exit !== 0) status = 'failed'
        const started = m?.started ?? (p.kind === 'start' ? item.ts : null)
        const ended = (m && m.status !== 'running' ? m.ended : null) ?? (endItem ? endItem.ts : null)
        push({
          kind: 'bg', status, exit, desc: p.desc,
          command: m?.command || p.desc, label: bgLabel(m?.command || p.desc, m?.description || p.desc),
          started: started ?? null, ended: ended ?? null, taskId: p.taskId || m?.id || null,
        }, i, item.id)
      }
      return
    }
    flush()
    const isGrouped = item.type === 'assistant' && prevType === 'assistant'
    blocks.push({ type: 'single', item, index: i, isGrouped })
    prevType = item.type
  })
  return blocks
}

/** Contagens de um grupo: operações, tarefas em segundo plano, rodando, falhas, nomes. */
export function summarizeOps(entries) {
  let tools = 0, bg = 0, running = 0, failed = 0
  const names = []
  for (const e of entries) {
    if (e.kind === 'tool') {
      if (e.name !== 'Saída') tools++
      if (e.name && e.name !== 'Saída' && !names.includes(e.name)) names.push(e.name)
      if (e.failed) failed++
    } else {
      bg++
      if (e.status === 'running') running++
      if (e.status === 'failed') failed++
    }
  }
  if (!tools && !bg) tools = entries.filter(e => e.kind === 'tool').length
  return { tools, bg, running, failed, names }
}

export function summaryLabel(entries) {
  const s = summarizeOps(entries)
  const parts = []
  if (s.tools) {
    const names = s.names.slice(0, 3).join(', ') + (s.names.length > 3 ? '…' : '')
    parts.push(`${s.tools} ${s.tools === 1 ? 'operação' : 'operações'}`)
    if (names) parts.push(names)
  }
  if (s.bg) {
    parts.push(`${s.bg} ${s.bg === 1 ? 'tarefa' : 'tarefas'} em segundo plano${s.running ? ` (${s.running} rodando)` : ''}`)
  }
  if (s.failed) parts.push(`${s.failed} falhou`)
  return parts.join(' · ')
}

/** Texto de tempo de uma tarefa: "rodando 12s" / "3s" / "". `nowMs` em milissegundos. */
export function bgTime(e, nowMs) {
  if (e.status === 'running') {
    return e.started ? formatElapsed((nowMs - e.started * 1000) / 1000) : ''
  }
  return e.started && e.ended ? formatElapsed(e.ended - e.started) : ''
}

export function entrySummary(e) {
  if (e.kind === 'bg') return e.label
  if (e.kind === 'proc') return oneLine(e.cmd, SUMMARY_MAX) || 'Processo em segundo plano'
  return e.summary ? oneLine(e.summary, SUMMARY_MAX) : (e.output ? oneLine(e.output, SUMMARY_MAX) : '')
}

// Estado "expandido" lembrado só enquanto o app está aberto (memória, não localStorage).
const openState = new Map()
export const getOpen = k => openState.get(k)
export const setOpen = (k, v) => { openState.set(k, v) }
export const resetOpenState = () => openState.clear()
export function isOpen(k, mode) {
  const v = openState.get(k)
  if (v !== undefined) return v
  return mode === 'expanded'
}
