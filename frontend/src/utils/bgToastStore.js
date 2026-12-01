// Pilha de avisos "tarefa concluída" (P40). Store mínimo fora do React (useSyncExternalStore).
let items = []
let seq = 0
const subs = new Set()
const emit = () => subs.forEach(f => f())

export const bgToasts = {
  push(toast) {
    const t = { id: ++seq, ...toast }
    items = [...items, t]
    emit()
    return t.id
  },
  dismiss(id) {
    const n = items.filter(t => t.id !== id)
    if (n.length !== items.length) { items = n; emit() }
  },
  clear() { items = []; emit() },
  get: () => items,
  subscribe(fn) { subs.add(fn); return () => subs.delete(fn) },
}
