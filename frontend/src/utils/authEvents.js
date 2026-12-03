// P54 — 401 em qualquer rota autenticada leva ao login UMA vez só (sem loop de recarregar).
// Módulo puro (sem React): api.js avisa, useAuth.js escuta e confere a sessão.
const listeners = new Set()
let fired = false

/** Rotas de autenticação nunca disparam o aviso (o próprio login/me tratam o 401). */
export function isAuthPath(path) {
  return /^\/api\/(auth|setup)\//.test(String(path || '').split('?')[0])
}

export function onUnauthorized(fn) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

/** Avisa os ouvintes. Só dispara na 1ª vez até alguém chamar resetUnauthorized() (login ok). */
export function notifyUnauthorized() {
  if (fired) return false
  fired = true
  listeners.forEach(fn => { try { fn() } catch { /* ouvinte não pode derrubar o app */ } })
  return true
}

export function resetUnauthorized() { fired = false }

/** Garante lista: resposta de erro ({error}) ou null viram [] em vez de quebrar um .filter. */
export function asList(v) { return Array.isArray(v) ? v : [] }
