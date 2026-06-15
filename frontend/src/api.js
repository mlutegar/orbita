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
