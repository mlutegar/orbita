// Lógica pura de modelo (sem React) — compartilhada e testável.
// Fonte de verdade do "modelo real" por aba. Ver obsidian: [[fonte-de-verdade]].

// Normaliza id p/ comparação: remove região (bedrock), prefixo de provider,
// sufixo de versão e sufixo de data. Evita falsa divergência. (#4)
export function normModel(id) {
  return (id || '').trim().toLowerCase()
    .replace(/.*\//, '')
    .replace(/^(us|eu|apac)\./, '')
    .replace(/^anthropic\./, '')
    .replace(/-v\d+:\d+$/, '')
    .replace(/[-@]\d{8}$/, '')
}

// Nome de exibição a partir da lista de /api/models (com fallback por normalização).
export function modelNameFor(id, modelList = []) {
  if (!id) return ''
  const found = modelList.find(m => m.id === id)
    || modelList.find(m => normModel(m.id) === normModel(id))
  if (found) return found.name
  return prettyModelId(id)
}

// Nome legível a partir do id quando a lista de modelos não o tem: "claude-sonnet-5-5" → "Sonnet 5.5".
// Versão com ponto ("5.5", "4.6"); sufixos de data/região/versão do provider são ignorados. (P44)
export function prettyModelId(id) {
  const s = normModel(id).replace(/^claude-/, '').replace(/-latest$/, '')
  const cap = w => w.charAt(0).toUpperCase() + w.slice(1)
  const m = s.match(/^(opus|sonnet|haiku)-(\d+)(?:-(\d+))?$/)
  if (m) return `${cap(m[1])} ${m[2]}${m[3] ? '.' + m[3] : ''}`
  const l = s.match(/^(\d+)(?:-(\d+))?-(opus|sonnet|haiku)$/)
  if (l) return `${cap(l[3])} ${l[1]}${l[2] ? '.' + l[2] : ''}`
  return s.replace(/(\d)-(\d)/g, '$1.$2').replace(/-/g, ' ').replace(/\b[a-z]/g, c => c.toUpperCase())
}

// Deriva o estado de exibição do modelo no header de uma aba Claude.
export function deriveModelHeader(tab, globalClaudeModel, provider, modelList = []) {
  const isClaude = provider === 'claude'
  const selectedModelId = isClaude ? (tab?.model || globalClaudeModel) : null
  const actualModelId = isClaude ? (tab?.actualModel || null) : null
  const isAutoModel = isClaude && !tab?.model
  const actualConfirmed = isClaude && !!tab?.actualModelConfirmed
  const currentModelId = actualModelId || selectedModelId
  const shortName = (modelNameFor(currentModelId, modelList) || 'Claude').replace(/^Claude\s+/i, '') || 'Claude'
  const currentModelName = isAutoModel ? `Auto · ${shortName}` : shortName
  const modelMismatch = isClaude && !isAutoModel && !!actualModelId && actualConfirmed
    && !!tab?.model && normModel(actualModelId) !== normModel(tab.model)
  return { selectedModelId, actualModelId, isAutoModel, actualConfirmed, currentModelId, currentModelName, modelMismatch }
}

// Linha compacta da tela "Modelo": separa descrição curta, contexto e preço (P38).
// A descrição do servidor vem como "Texto • 1M ctx • $2/10 MTok"; input_mtok/output_mtok
// (quando existem) têm prioridade para o preço.
export function modelRowInfo(m) {
  const parts = String(m?.description || '').split('•').map(s => s.trim()).filter(Boolean)
  let price = ''
  let ctx = m?.context ? `${m.context} ctx` : ''
  const text = []
  for (const p of parts) {
    if (/^\$[\d.]+\s*\/\s*[\d.]+/.test(p)) { price = p.replace(/\s*MTok\s*$/i, '').trim(); continue }
    if (/\bctx\b/i.test(p)) { if (!ctx) ctx = p; continue }
    text.push(p)
  }
  if (m?.input_mtok != null && m?.output_mtok != null) price = `$${m.input_mtok}/${m.output_mtok}`
  return { desc: text.join(' · '), ctx, price: price ? `${price} /MTok` : '' }
}
