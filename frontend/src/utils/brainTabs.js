// P10.1.40 — abas abertas dentro do modo Brain. Funções PURAS (testáveis em Node, sem React/DOM).

const pathKey = (p) => String(p || '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()

export const TAB_STATE_TEXT = { running: 'executando', waiting: 'aguardando você', done: 'concluída', interrupted: 'interrompida', idle: 'ociosa' }

const hasBackground = (tab) => (tab?.bgTasks || []).some(t => t.status === 'running') || Object.values(tab?.agents || {}).some(a => a.status === 'running')

/** `view`: estado derivado da última execução de prompt desta aba (deriveExecState), se houver. */
export function tabStateOf(tab, view) {
  if (tab?.permId) return 'waiting'
  if (tab?.busy || hasBackground(tab) || view === 'waiting_bg') return 'running'
  if (view === 'interrupted' || view === 'stopped' || view === 'failed' || view === 'unknown') return 'interrupted'
  if (view === 'completed') return 'done'
  return 'idle'
}

/** Última execução (mais recente) ligada à aba, entre todos os projetos carregados. */
export function latestRunForTab(byProject = {}, tabKey) {
  let best = null
  for (const p of Object.values(byProject)) for (const r of Object.values(p?.runs || {})) {
    if (r.tab_key === tabKey && (!best || (r.created_at || 0) > (best.created_at || 0))) best = r
  }
  return best
}

export function lastActivityTs(tab) {
  const items = tab?.items || []
  for (let i = items.length - 1; i >= 0; i--) if (Number(items[i]?.ts)) return Number(items[i].ts)
  return 0
}

/**
 * Motivos para pedir confirmação antes de fechar (vazio = fecha direto). `tab`: estado da tela; `check`: resposta de
 * /api/close/check (sinais reais do servidor + git somente leitura). `check === null` = a verificação falhou.
 */
export function closeReasons(tab, check) {
  const out = []
  if (tab?.permId || check?.pending) out.push('há autorização ou pergunta aguardando resposta')
  if (tab?.busy || check?.busy) out.push('está executando (a tarefa será interrompida)')
  if (hasBackground(tab) || check?.bg) out.push('há trabalho em andamento (tarefa em segundo plano)')
  if (check === null) out.push('não foi possível verificar o estado da aba')
  else if (check?.git?.state === 'dirty') out.push(`há alterações não commitadas (${check.git.count})`)
  else if (check?.git?.state === 'unverifiable' && check.git.timed_out) out.push('não foi possível verificar alterações não commitadas')
  return out
}

/** Caminhos de um Brain (atual, chave e apelidos): a mesma regra do `open_tab` do servidor (P10.1.38). */
export const projectPaths = (p) => [p?.path, p?.key, ...(p?.aliases || [])].filter(Boolean)
export const inProject = (tabPath, paths) => [].concat(paths || []).some(x => x && pathKey(x) === pathKey(tabPath))

/** Abas do escopo, agrupadas por projeto. `scope`: 'project' | 'all'. `paths`: caminho(s) do projeto. */
export function groupTabs(tabs = {}, tabOrder = [], scope = 'project', paths = []) {
  const groups = new Map()
  for (const key of tabOrder) {
    const t = tabs[key]
    if (!t) continue
    const pk = pathKey(t.path)
    if (scope === 'project' && !inProject(t.path, paths)) continue
    if (!groups.has(pk)) groups.set(pk, { id: pk, name: t.projectName || t.folderName || pk.split('/').pop() || 'Sem projeto', keys: [] })
    groups.get(pk).keys.push(key)
  }
  return [...groups.values()]
}

export const sameProject = (a, b) => pathKey(a) === pathKey(b)

/** Número de abas abertas de um Brain: o MESMO agrupamento da lista "Abas abertas (N)". */
export const countTabs = (tabs, tabOrder, project) => groupTabs(tabs, tabOrder, 'project', projectPaths(project)).reduce((n, g) => n + g.keys.length, 0)

const HALTED = ['stopped', 'interrupted']
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`

/** Textos (title/aria-label) dos indicadores de cada Brain. `runs`: execuções do projeto (para dizer quantas estão paradas). */
export function indicatorLabels({ tabs = 0, active = 0, awaiting = 0 }, runs = []) {
  const halted = runs.filter(r => !['done', 'failed', 'cancelled', 'unknown'].includes(r.outcome) && HALTED.includes(r.real?.state)).length
  return {
    tabs: plural(tabs, 'aba aberta', 'abas abertas'),
    run: halted
      ? `${plural(active, 'execução não concluída', 'execuções não concluídas')} (${plural(halted, 'parada ou interrompida', 'paradas ou interrompidas')})`
      : plural(active, 'execução em andamento', 'execuções em andamento'),
    report: plural(awaiting, 'relatório aguardando análise', 'relatórios aguardando análise'),
  }
}
