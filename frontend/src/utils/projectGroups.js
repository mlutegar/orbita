// P44 — agrupar abas do mesmo projeto automaticamente (opção manual, desligada por padrão).
// Lógica pura (sem React), usada pela Sidebar (e o drawer do celular) e pela Visão Geral.
import { runningTasks } from './bgTasks.js'
import { projectLabel } from './overview.js'

/** Identidade do projeto = caminho normalizado (barras, caixa, barra final). */
export function projectId(tab) {
  return String(tab?.path || '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
}

/**
 * Separa as chaves em: as que estão num grupo MANUAL (ficam no grupo manual, intocadas) e o resto,
 * agrupado por projeto na ordem em que cada projeto aparece. Não altera nada dos grupos manuais.
 * Retorna { manual: [chaves], projects: [{ id, name, path, keys, working, bg, cost }] }.
 */
export function groupKeysByProject(keys, tabs, { tabGroups = {}, tabGroupAssign = {}, tabUsd = {} } = {}) {
  const manual = []
  const byId = new Map()
  for (const k of keys) {
    const tab = tabs[k]
    if (!tab) continue
    const gid = tabGroupAssign[k]
    if (gid && tabGroups[gid]) { manual.push(k); continue }
    const id = projectId(tab) || '__sem_projeto__'
    let g = byId.get(id)
    if (!g) {
      g = { id, name: projectLabel(tab) || 'Sem projeto', path: tab.path || '', keys: [], working: 0, bg: 0, cost: 0 }
      byId.set(id, g)
    }
    g.keys.push(k)
    if (tab.busy || tab.permId) g.working += 1
    g.bg += runningTasks(tab.bgTasks).length
    g.cost += Number(tabUsd[k]) || 0
  }
  return { manual, projects: [...byId.values()] }
}
