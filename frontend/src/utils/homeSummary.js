// P10.1.25 (parte A) — números e itens recentes da Home, derivados do que o cliente JÁ tem (sem requisição extra).

/** Abas abertas, em execução e aguardando autorização. */
export function tabsSummary(tabs = {}, tabOrder = []) {
  const keys = (tabOrder && tabOrder.length ? tabOrder : Object.keys(tabs)).filter(k => tabs[k])
  let running = 0, waiting = 0
  for (const k of keys) {
    const t = tabs[k]
    if (t.permId) waiting++
    else if (t.busy) running++
  }
  return { open: keys.length, running, waiting }
}

export const REPORT_AWAITING = ['available', 'pending_review']
const isTerminalRun = (r) => ['done', 'failed', 'cancelled', 'unknown'].includes(r?.outcome)

/** Execuções ativas e relatórios aguardando análise, só dos projetos cujo histórico já está no store. */
export function brainSummary(byProject = {}) {
  let active = 0, awaiting = 0
  for (const proj of Object.values(byProject)) {
    for (const r of Object.values(proj?.runs || {})) {
      if (!isTerminalRun(r)) active++
      else if (REPORT_AWAITING.includes(r.report_state)) awaiting++
    }
  }
  return { active, awaiting }
}

/** Últimas abas: as que pedem atenção primeiro, depois a ativa, depois as mais novas (final da ordem). */
export function recentTabs(tabs = {}, tabOrder = [], activeKey = null, limit = 4) {
  const keys = (tabOrder || []).filter(k => tabs[k])
  const rank = (k) => (tabs[k].permId ? 0 : tabs[k].busy ? 1 : k === activeKey ? 2 : 3)
  return keys.map((k, i) => ({ k, i })).sort((a, b) => rank(a.k) - rank(b.k) || b.i - a.i).slice(0, limit)
    .map(({ k }) => ({ key: k, name: tabs[k].name || tabs[k].projectName || 'Aba', project: tabs[k].projectName || tabs[k].folderName || '', busy: !!tabs[k].busy, waiting: !!tabs[k].permId }))
}

/** Últimos Brains: o último usado primeiro, depois os demais do cadastro (sem repetir). */
export function recentBrains(cfg, last, limit = 4) {
  const list = (cfg?.projects || []).map(p => ({ path: p.path, name: `${p.name} Brain`, off: p.available === false }))
  const out = []
  const push = (it) => { if (it && !out.some(o => o.path === it.path)) out.push(it) }
  if (last && last.chosen) {
    if (last.project === 'global') push({ path: 'global', name: 'Brain global', off: false })
    else push(list.find(p => p.path === last.project))
  }
  list.forEach(push)
  return out.slice(0, limit)
}
