// P10.1.30 — ID de modelo personalizado: validação de formato (espelha cw/model_catalog.validate_model_id).
// O servidor valida de novo; aqui é só para dar o erro na hora. O ID segue ao Claude Code como UM argumento
// (nunca concatenado em comando), então os caracteres de shell são recusados já na digitação.
const MODEL_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._:@[\]-]{0,99}$/

export function validateModelId(raw) {
  const s = typeof raw === 'string' ? raw.trim() : ''
  if (!s) return { ok: false, id: '', error: 'Digite o ID do modelo.' }
  if (s.length > 100) return { ok: false, id: '', error: 'ID muito longo (máximo 100 caracteres).' }
  if (/\s/.test(s)) return { ok: false, id: '', error: 'O ID não pode ter espaços.' }
  if (!/^[A-Za-z0-9]/.test(s)) return { ok: false, id: '', error: 'O ID deve começar com letra ou número.' }
  if (!MODEL_ID_RE.test(s)) return { ok: false, id: '', error: 'ID inválido: use só letras, números e . _ - : @ [ ]' }
  return { ok: true, id: s, error: '' }
}

// "Atualizado hoje às 14:05" / "há 3 dias" — a partir do epoch em segundos que o servidor devolve.
export function catalogCheckedLabel(catalog, now = Date.now()) {
  const ts = catalog?.last_ok
  if (!ts) return catalog?.source === 'none' ? 'Ainda não consultado' : ''
  const d = new Date(ts * 1000)
  const hhmm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
  const days = Math.floor((now - d.getTime()) / 86400000)
  if (days <= 0) return `Atualizado hoje às ${hhmm}`
  if (days === 1) return `Atualizado ontem às ${hhmm}`
  return `Atualizado há ${days} dias`
}
