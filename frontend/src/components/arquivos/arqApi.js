// P10.1.42 — chamadas do modo Arquivos (somente leitura). Autenticação: cookie da sessão (+ ?t= do token legado).
import { T } from '../../api'

export function arqUrl(what, params = {}) {
  const qs = Object.entries({ ...params, t: T })
    .filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false)
    .map(([k, v]) => `${k}=${encodeURIComponent(v === true ? '1' : v)}`)
    .join('&')
  return `/api/arquivos/${what}${qs ? `?${qs}` : ''}`
}

async function read(r) {
  let data = null
  try { data = await r.json() } catch { data = null }
  return { ok: r.ok, status: r.status, data }
}
const offline = { ok: false, status: 0, data: { error: 'Sem conexão com o Órbita' } }

export async function arqGet(what, params, signal) {
  try { return await read(await fetch(arqUrl(what, params), { signal, cache: 'no-store' })) }
  catch (e) { return e?.name === 'AbortError' ? { ok: false, aborted: true, data: null } : offline }
}

export async function arqPost(what, body) {
  try {
    return await read(await fetch(arqUrl(what), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }))
  } catch { return offline }
}
