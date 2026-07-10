// Token: vem da query (?t=) e é persistido no localStorage para que o app
// aberto pela tela inicial (PWA / standalone, sem query) continue autenticado.
function resolveToken() {
  const fromQuery = new URLSearchParams(location.search).get('t')
  try {
    if (fromQuery) {
      localStorage.setItem('cw_token', fromQuery)
      return fromQuery
    }
    return localStorage.getItem('cw_token') || ''
  } catch {
    return fromQuery || ''
  }
}

const T = resolveToken()

export { T }

export function api(path, body) {
  return fetch(path + '?t=' + encodeURIComponent(T), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {}),
  })
}

export function apiFetch(path) {
  const sep = path.includes('?') ? '&' : '?'
  return fetch(path + sep + 't=' + encodeURIComponent(T))
}

/** Formata um valor monetário em dólares com 4 casas decimais. */
export function formatCost(value) {
  return '$' + Number(value || 0).toFixed(4)
}
