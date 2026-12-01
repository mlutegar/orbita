// Utilitários puros da Visão Geral (P40) — testáveis em Node.
import { runningTasks } from './bgTasks.js'

/** Markdown -> texto simples de uma só linha (sem **, `, #, links, listas). */
export function plainText(md) {
  let s = String(md || '')
  s = s.replace(/```[a-zA-Z0-9_+-]*\n?([\s\S]*?)```/g, ' $1 ')
  s = s.replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
  s = s.replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
  s = s.replace(/^\s{0,3}#{1,6}\s+/gm, '')
  s = s.replace(/^\s*>\s?/gm, '')
  s = s.replace(/^\s*([-*+]|\d+[.)])\s+/gm, '')
  s = s.replace(/(\*\*|__)(.*?)\1/g, '$2')
  s = s.replace(/(^|[\s(])[*_]([^*_\n]+)[*_](?=$|[\s).,;:!?])/g, '$1$2')
  s = s.replace(/~~(.*?)~~/g, '$1')
  s = s.replace(/`([^`]*)`/g, '$1')
  s = s.replace(/^\s*([-*_]\s*){3,}$/gm, '')
  s = s.replace(/\*\*/g, '')
  return s.replace(/\s+/g, ' ').trim()
}

/** Última resposta útil da aba, em texto simples (até `max` caracteres). */
export function lastReply(tab, max = 240) {
  const items = tab?.items || []
  for (let i = items.length - 1; i >= 0; i--) {
    const it = items[i]
    if ((it.type === 'assistant' || it.type === 'error' || it.type === 'user') && it.text) {
      const t = plainText(it.text)
      if (t) return t.length > max ? t.slice(0, max - 1) + '…' : t
    }
  }
  return ''
}

/** Estado do card: waiting | working | error | done. */
export function tabState(tab) {
  if (tab?.permId) return 'waiting'
  if (tab?.busy) return 'working'
  const items = tab?.items || []
  const last = [...items].reverse().find(i => i.type !== 'sys' && i.type !== 'tool')
  if (last?.type === 'error') return 'error'
  return 'done'
}

export const STATE_LABEL = { waiting: 'Aguardando', working: 'Trabalhando', done: 'Finalizado', error: 'Erro' }

/** Momento (segundos) da última atividade: última mensagem com data ou tarefa em segundo plano. */
export function activityOf(tab) {
  let t = 0
  const items = tab?.items || []
  for (let i = items.length - 1; i >= 0 && i >= items.length - 5; i--) if (items[i].ts) { t = Math.max(t, items[i].ts); break }
  for (const b of tab?.bgTasks || []) t = Math.max(t, b.ended || b.started || 0)
  return t
}

export const FILTERS = [
  { id: 'all', label: 'Todas' },
  { id: 'working', label: 'Trabalhando' },
  { id: 'bg', label: 'Com segundo plano' },
  { id: 'done', label: 'Finalizadas' },
]

export function matchesFilter(tab, filter) {
  const st = tabState(tab)
  if (filter === 'working') return st === 'working' || st === 'waiting'
  if (filter === 'bg') return runningTasks(tab?.bgTasks).length > 0
  if (filter === 'done') return st === 'done' || st === 'error'
  return true
}

/** Filtra por estado e busca no nome (aba ou projeto), ordena por atividade se pedido. Devolve chaves. */
export function selectTabs(keys, tabs, { filter = 'all', query = '', sort = 'order' } = {}) {
  const q = query.trim().toLowerCase()
  let out = keys.filter(k => tabs[k] && matchesFilter(tabs[k], filter)
    && (!q || `${tabs[k].name || ''} ${projectLabel(tabs[k])}`.toLowerCase().includes(q)))
  if (sort === 'recent') {
    const idx = Object.fromEntries(keys.map((k, i) => [k, i]))
    out = [...out].sort((a, b) => (activityOf(tabs[b]) - activityOf(tabs[a])) || (idx[a] - idx[b]))
  }
  return out
}

/** Nome de exibição do projeto: nome renomeado > nome da pasta > último trecho do caminho. */
export function projectLabel(tab) {
  const p = String(tab?.path || '').replace(/[\\/]+$/, '')
  return tab?.projectName || tab?.folderName || p.split(/[\\/]/).pop() || ''
}
