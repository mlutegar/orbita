// P57 — grupos visíveis na lista. Lógica pura (sem React).
/**
 * Filtra a ordem de grupos: existentes e, com `hide`, só os que têm alguma aba aberta.
 * `keep` (grupo recém-criado, ainda vazio) nunca é escondido.
 */
export function visibleGroupIds(order, { groups = {}, assign = {}, tabs = {}, hide = false, keep = null } = {}) {
  const used = new Set()
  if (hide) for (const [k, gid] of Object.entries(assign)) if (tabs[k]) used.add(gid)
  return (order || []).filter(gid => groups[gid] && (!hide || used.has(gid) || gid === keep))
}
