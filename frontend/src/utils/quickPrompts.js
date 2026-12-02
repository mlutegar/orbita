// P44 — Quick Prompts em cards: filtros e ações (sem React, testável).

export const ACTIONS = [
  { key: 'insert', label: 'Inserir na caixa' },
  { key: 'send', label: 'Enviar direto' },
  { key: 'queue', label: 'Enfileirar' },
]
export const DEVICES = [
  { key: 'both', label: 'Celular e PC' },
  { key: 'mobile', label: 'Só no celular' },
  { key: 'desktop', label: 'Só no PC' },
]

export function samePath(a, b) {
  const n = s => String(s || '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
  return !!a && !!b && n(a) === n(b)
}

/** Cards que aparecem agora: ativos, no aparelho certo e no projeto certo. */
export function visibleCards(cards, { isMobile, path }) {
  return (Array.isArray(cards) ? cards : []).filter(c => {
    if (!c || c.enabled === false) return false
    if (c.devices === 'mobile' && !isMobile) return false
    if (c.devices === 'desktop' && isMobile) return false
    if (c.scope === 'projects') return (c.projects || []).some(p => samePath(p, path))
    return true
  })
}

export function newCard(partial = {}) {
  return {
    id: 'qp_' + Math.random().toString(16).slice(2, 10), name: 'Novo prompt', icon: 'message-square', text: '',
    action: 'insert', scope: 'all', projects: [], enabled: true, devices: 'both', ...partial,
  }
}

/** Exporta/importa: valida o JSON e devolve os cards (ids novos se colidirem). */
export function parseImport(raw, existing = []) {
  let data
  try { data = typeof raw === 'string' ? JSON.parse(raw) : raw } catch { throw new Error('Arquivo não é um JSON válido') }
  const list = Array.isArray(data) ? data : data?.cards
  if (!Array.isArray(list)) throw new Error('JSON sem a lista "cards"')
  const used = new Set(existing.map(c => c.id))
  const out = []
  for (const c of list) {
    if (!c || typeof c !== 'object' || (!c.text && !c.name)) continue
    let id = String(c.id || '')
    if (!id || used.has(id)) id = 'qp_' + Math.random().toString(16).slice(2, 10)
    used.add(id)
    out.push(newCard({ ...c, id }))
  }
  if (!out.length) throw new Error('Nenhum prompt válido no arquivo')
  return out
}

export function exportJson(cards) {
  return JSON.stringify({ app: 'orbita', kind: 'quick-prompts', version: 1, cards }, null, 2)
}

/** Filtro da lista "ver todos": nome ou texto. */
export function filterCards(cards, q) {
  const s = String(q || '').trim().toLowerCase()
  if (!s) return cards
  return cards.filter(c => (c.name || '').toLowerCase().includes(s) || (c.text || '').toLowerCase().includes(s))
}
