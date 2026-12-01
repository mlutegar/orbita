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
  return id.replace(/^claude-/, '').replace(/-/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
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
