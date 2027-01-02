// P10.1.36 — barra lateral por modo (Início | Abas | Brain). Funções PURAS (testáveis em Node, sem React/DOM).
// A TABELA DE DESTINO abaixo é a fonte única de "onde foi parar cada item da barra antiga": o teste automatizado confere
// que nenhum item ficou sem destino e que cada barra mostra só o conteúdo do seu modo.
import { REPORT_AWAITING } from './homeSummary.js'
import { latestRunForTab, tabStateOf, projectPaths, inProject, groupTabs } from './brainTabs.js'
import { deriveExecState } from '../components/obrain/execState.js'

/** Modo efetivo da barra: telas globais (Configurações) mantêm o modo de onde o usuário veio. */
export function nextUiMode(prevMode, prevScreen, nextScreen, modeOfScreen) {
  if (nextScreen === 'settings') return prevMode || modeOfScreen(prevScreen)
  return modeOfScreen(nextScreen)
}

/**
 * Inventário da barra lateral ANTERIOR (rc40) e destino de cada item.
 * dest: 'home' | 'abas' | 'brain' | 'common' (rodapé/cabeçalho comum a todos os modos).
 * via: como continua acessível quando não está na barra do modo ativo.
 */
export const SIDEBAR_INVENTORY = [
  // cabeçalho
  { id: 'logo-status',      legacy: 'Cabeçalho: logo Órbita + indicador conectado/desconectado', dest: 'common', via: 'cabeçalho comum' },
  { id: 'abrir-celular-hdr', legacy: 'Cabeçalho: ícone "Abrir no celular" (QR)', dest: 'common', via: 'cabeçalho/rodapé comum' },
  { id: 'mode-switch',      legacy: 'Alternador Início | Abas | Brain', dest: 'common', via: 'cabeçalho comum (desktop) e faixa superior (celular)' },
  // navegação
  { id: 'nav-chat',         legacy: 'Navegação: Chat (conversa ativa)', dest: 'abas', via: 'modo Abas' },
  { id: 'nav-abas',         legacy: 'Navegação: Abas (visão geral) + selo de alertas', dest: 'abas', via: 'modo Abas' },
  { id: 'nav-nova',         legacy: 'Navegação: Nova aba (Ctrl+T)', dest: 'abas', via: 'modo Abas; atalho "Nova aba" também no Início' },
  { id: 'nav-terminal',     legacy: 'Navegação: Terminal do projeto', dest: 'abas', via: 'modo Abas' },
  { id: 'nav-brain',        legacy: 'Navegação: Brain (último usado)', dest: 'brain', via: 'modo Brain (lista de Brains); alternador; atalho "Abrir Brain" no Início' },
  // Brains
  { id: 'sb-brains',        legacy: 'Seção BRAINS (global + por projeto, busca, indicador respondendo)', dest: 'brain', via: 'modo Brain' },
  // abas
  { id: 'tab-search',       legacy: 'Busca de aba/grupo e busca dentro das mensagens', dest: 'abas', via: 'modo Abas' },
  { id: 'tab-select',       legacy: 'Seleção múltipla (fechar / mover para grupo)', dest: 'abas', via: 'modo Abas' },
  { id: 'tab-groups',       legacy: 'Grupos de abas (criar, renomear, cor, reordenar, recolher), agrupar por projeto', dest: 'abas', via: 'modo Abas' },
  { id: 'tab-list',         legacy: 'Lista de abas abertas com estado (executando / aguardando / concluída), custo, menu de contexto', dest: 'abas', via: 'modo Abas' },
  { id: 'file-tabs',        legacy: 'Abas "Arquivos · projeto"', dest: 'abas', via: 'modo Abas' },
  { id: 'closed-tabs',      legacy: 'Fechadas recentemente (reabrir)', dest: 'abas', via: 'modo Abas' },
  // rodapé
  { id: 'settings',         legacy: 'Rodapé: Configurações (+ bolinha de nova versão)', dest: 'common', via: 'rodapé comum' },
  { id: 'abrir-celular',    legacy: 'Rodapé: Abrir no celular', dest: 'common', via: 'rodapé comum' },
  { id: 'menu-global',      legacy: 'Rodapé: Menu global', dest: 'common', via: 'rodapé comum' },
  { id: 'theme',            legacy: 'Rodapé: tema claro/escuro', dest: 'common', via: 'rodapé comum' },
  { id: 'resize',           legacy: 'Alça de redimensionar e recolher/expandir', dest: 'common', via: 'todos os modos' },
  // recolhida (rail)
  { id: 'rail-home',        legacy: 'Recolhida: Início', dest: 'common', via: 'alternador recolhido (3 botões)' },
  { id: 'rail-groups',      legacy: 'Recolhida: grupos com popover de abas', dest: 'abas', via: 'modo Abas' },
  { id: 'rail-search',      legacy: 'Recolhida: busca de aba/grupo', dest: 'abas', via: 'modo Abas' },
]

/** O que cada modo MOSTRA (ids de blocos). Um bloco só pertence a um modo (ou ao comum). */
export const MODE_BLOCKS = {
  home:  ['home-shortcuts', 'home-pending', 'home-recents', 'home-update'],
  abas:  ['nav-chat', 'nav-abas', 'nav-nova', 'nav-terminal', 'tab-search', 'tab-select', 'tab-groups', 'tab-list', 'file-tabs', 'closed-tabs'],
  brain: ['sb-brains', 'brain-conversa'],
  arquivos: ['arq-recent', 'arq-roots', 'arq-add'],   // P10.1.42
  common: ['logo-status', 'abrir-celular-hdr', 'mode-switch', 'settings', 'abrir-celular', 'menu-global', 'theme', 'resize'],
}

/** Itens do inventário sem destino conhecido (deve ser vazio). */
export function itemsWithoutDestination(inventory = SIDEBAR_INVENTORY, blocks = MODE_BLOCKS) {
  const shown = new Set(Object.values(blocks).flat())
  const aliases = { 'nav-brain': 'sb-brains', 'rail-home': 'mode-switch', 'rail-groups': 'tab-groups', 'rail-search': 'tab-search' }
  return inventory.filter(it => !shown.has(it.id) && !shown.has(aliases[it.id]))
}

/** Blocos que aparecem em mais de um modo (deve ser vazio, exceto o comum). */
export function sharedBlocks(blocks = MODE_BLOCKS) {
  const seen = {}, dup = []
  for (const m of ['home', 'abas', 'brain', 'arquivos']) for (const b of blocks[m]) { if (seen[b]) dup.push(b); seen[b] = m }
  return dup
}

// ── pendências gerais do Início ─────────────────────────────────────────────────────────────────

const isTerminalRun = (r) => ['done', 'failed', 'cancelled', 'unknown'].includes(r?.outcome)

/** Caminho (parâmetro de projeto usado nas telas) a partir da chave normalizada do servidor. */
export function projectParamOf(key, keyMap = {}, projects = []) {
  for (const p of projects) if ((keyMap[p.path] || p.path) === key) return p.path
  for (const [param, k] of Object.entries(keyMap)) if (k === key) return param
  return key
}

/**
 * Pendências gerais, SÓ com o que o cliente já tem (abas do SSE, execuções, lote de sessões, contagem de mensagens).
 * Retorna só itens com contagem > 0, já com o destino:
 *   { id, count, label, target: { kind:'tab'|'brain'|'wrap', ... } }
 */
export function pendingItems({ tabs = {}, tabOrder = [], byProject = {}, keyMap = {}, projects = [], wrapSuggested = [], msgWaiting = {}, isInterrupted } = {}) {
  const out = []
  const keys = (tabOrder && tabOrder.length ? tabOrder : Object.keys(tabs)).filter(k => tabs[k])

  // relatórios aguardando análise (por projeto) e execuções interrompidas · recuperáveis
  let awaiting = 0, awaitingProj = null, interrupted = 0, interruptedProj = null
  for (const [key, proj] of Object.entries(byProject)) {
    for (const r of Object.values(proj?.runs || {})) {
      if (isTerminalRun(r) && !(r.real && r.real.state === 'interrupted') && REPORT_AWAITING.includes(r.report_state)) {
        awaiting++; awaitingProj = awaitingProj || projectParamOf(key, keyMap, projects)
      } else if (isInterrupted && isInterrupted(r, tabs[r.tab_key])) {
        interrupted++; interruptedProj = interruptedProj || projectParamOf(key, keyMap, projects)
      }
    }
  }
  // execuções (e abas) aguardando você: autorização/pergunta pendente na aba
  const waitingTabs = keys.filter(k => tabs[k].permId)
  if (waitingTabs.length) out.push({ id: 'waiting', count: waitingTabs.length, label: waitingTabs.length === 1 ? 'aguardando você (autorização ou pergunta)' : 'aguardando você (autorização ou pergunta)', target: { kind: 'tab', key: waitingTabs[0] } })
  if (awaiting) out.push({ id: 'reports', count: awaiting, label: awaiting === 1 ? 'relatório aguardando análise' : 'relatórios aguardando análise', target: { kind: 'brain', project: awaitingProj, tab: 'prompts' } })
  if (interrupted) out.push({ id: 'interrupted', count: interrupted, label: interrupted === 1 ? 'execução interrompida · recuperável' : 'execuções interrompidas · recuperáveis', target: { kind: 'brain', project: interruptedProj, tab: 'prompts' } })
  if (wrapSuggested.length) out.push({ id: 'wrap', count: wrapSuggested.length, label: wrapSuggested.length === 1 ? 'sessão concluída pode ser fechada' : 'sessões concluídas podem ser fechadas', target: { kind: 'wrap' } })
  let msgs = 0, msgProj = null
  for (const [p, n] of Object.entries(msgWaiting)) if (n > 0) { msgs += n; msgProj = msgProj || p }
  if (msgs) out.push({ id: 'messages', count: msgs, label: msgs === 1 ? 'mensagem aguardando resposta' : 'mensagens aguardando resposta', target: { kind: 'brain', project: msgProj, tab: 'mensagens' } })
  return out
}

const LIVE_REAL = ['running', 'waiting', 'waiting_bg']          // session_state: execução ativa agora
const HALTED_VIEW = ['interrupted', 'stopped']
const CONCLUDED = ['done', 'failed', 'cancelled']

/**
 * P10.1.47 — indicadores por Brain: `active` = ativas AGORA (executando, segundo plano, autorização ou pergunta), `interrupted` =
 * interrompidas/paradas recuperáveis, `awaiting` = relatórios aguardando análise. `project`: caminho ou item do cadastro.
 * As execuções são achadas pela chave normalizada do servidor mesmo sem `keyMap` (Brain que não tinha execução quando foi lido).
 * Com a aba na tela, vale o MESMO estado da linha em "Abas abertas".
 */
export function brainIndicators(byProject = {}, keyMap = {}, project = '', tabs = {}) {
  const paths = typeof project === 'string' ? [project] : projectPaths(project)
  const mapped = paths.map(p => keyMap[p] || p)
  const runs = {}
  for (const [k, proj] of Object.entries(byProject)) {
    if (mapped.includes(k) || inProject(k, paths)) Object.assign(runs, proj?.runs)
  }
  const active = new Set()
  for (const [key, t] of Object.entries(tabs || {})) {
    if (!t || !inProject(t.path, paths)) continue
    const run = latestRunForTab(byProject, key)
    const view = run ? deriveExecState(run, null, t) : null
    if (['running', 'waiting'].includes(tabStateOf(t, view))) active.add(key)
  }
  let interrupted = 0, awaiting = 0
  for (const r of Object.values(runs)) {
    const tab = tabs?.[r.tab_key]
    const view = deriveExecState(r, null, tab)
    if (!r.closed_at && !CONCLUDED.includes(r.outcome) && HALTED_VIEW.includes(view)) { interrupted++; continue }
    if (isTerminalRun(r)) { if (REPORT_AWAITING.includes(r.report_state)) awaiting++; continue }
    if (r.closed_at) continue
    // aba na tela já foi contada acima; sem ela (sessão fora do Órbita, abas ainda não carregadas) vale o estado do servidor
    if (!tab && (!r.real || LIVE_REAL.includes(r.real.state))) active.add(r.tab_key || r.id)
  }
  return { active: active.size, interrupted, awaiting }
}

/** P10.1.53 — abas abertas do Brain e quantas estão ativas (mesmo estado da linha em "Abas abertas"). */
export function brainTabCounts(byProject = {}, tabs = {}, tabOrder = [], project = {}) {
  const keys = groupTabs(tabs, tabOrder, 'project', projectPaths(project)).flatMap(g => g.keys)
  const running = keys.filter(k => {
    const run = latestRunForTab(byProject, k)
    return ['running', 'waiting'].includes(tabStateOf(tabs[k], run ? deriveExecState(run, null, tabs[k]) : null))
  }).length
  return { open: keys.length, running }
}

export const BRAIN_ORDERS = ['ativos', 'recentes', 'az']

const pathKey = (p) => String(p || '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()

/**
 * P10.1.38 — ordem da lista de Brains. Brain global sempre primeiro. `ativos`: grupo (abas abertas / execução / aguardando você /
 * relatório pendente) antes dos demais; dentro de cada grupo, último uso (desc) e depois nome. `recentes`: só último uso. `az`: nome.
 * `signals(item)` -> { open, running, waiting, awaiting } (booleanos/contagens).
 */
export function orderBrains(items = [], order = 'ativos', signals = () => ({})) {
  const byName = (a, b) => String(a.name || '').localeCompare(String(b.name || ''), 'pt', { sensitivity: 'base' })
  const used = (i) => Number(i.last_used) || 0
  const rec = (a, b) => used(b) - used(a) || byName(a, b)
  const grp = (i) => { const s = signals(i) || {}; return (s.open || s.running || s.waiting || s.awaiting) ? 0 : 1 }
  const cmp = order === 'az' ? byName : order === 'recentes' ? rec : (a, b) => grp(a) - grp(b) || rec(a, b)
  const global = items.filter(i => i.global), rest = items.filter(i => !i.global)
  return [...global, ...rest.sort(cmp)]
}

/** Sinais de um Brain para a ordenação: aba aberta (servidor), execução ativa, relatório pendente, aba do projeto aguardando você. */
export function brainSignals(item, { byProject, keyMap, tabs } = {}) {
  const ind = brainIndicators(byProject, keyMap, item, tabs)
  const pks = [item.path, item.key, ...(item.aliases || [])].filter(Boolean).map(pathKey)
  const waiting = Object.values(tabs || {}).some(t => t && t.permId && pks.includes(pathKey(t.path)))
  return { open: !!item.open_tab, running: ind.active > 0, awaiting: ind.awaiting > 0, waiting }
}
