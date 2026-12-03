// P61 — a lista de abas nunca cresce sozinha.

/** Ordem de abas só com chaves que existem em `tabs`, sem repetir (o servidor manda no que existe). */
export function pruneTabOrder(order, tabs) {
  const seen = new Set()
  return (order || []).filter(k => {
    if (!tabs || !tabs[k] || seen.has(k)) return false
    seen.add(k)
    return true
  })
}

/** Só o evento `load` (aba aberta/carregada pelo servidor) pode criar aba; qualquer outro evento
 *  de uma chave desconhecida (resto de aba fechada, evento atrasado após reconectar) é ignorado. */
export function canCreateTabFromEvent(type) {
  return type === 'load'
}

/** Id da requisição de "abrir aba": o servidor devolve a mesma aba se receber o mesmo id de novo. */
export function newRequestId() {
  try { if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID() } catch { /* sem crypto */ }
  return 'r' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10)
}

/** Uma chamada por vez para o mesmo pedido: o duplo clique/duplo toque devolve a promessa em andamento. */
export function singleFlight(run) {
  const inflight = new Map()
  return (id, ...args) => {
    if (inflight.has(id)) return inflight.get(id)
    const p = Promise.resolve().then(() => run(...args)).finally(() => inflight.delete(id))
    inflight.set(id, p)
    return p
  }
}
