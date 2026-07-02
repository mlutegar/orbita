const T = new URLSearchParams(location.search).get('t') || ''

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
