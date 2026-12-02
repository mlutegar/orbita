// P45 — chamadas da aba Arquivos. Autenticação: cookie da sessão (+ ?t= do token legado, como no resto do app).
import { T } from '../../api'

function qs(o) {
  return Object.entries(o)
    .filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false)
    .map(([k, v]) => `${k}=${encodeURIComponent(v === true ? '1' : v)}`)
    .join('&')
}

/** URL de um endpoint /api/pf/<what> (raw, text, info, tree, search). */
export function pfUrl(what, project, path, extra = {}) {
  return `/api/pf/${what}?${qs({ project, path, ...extra, t: T })}`
}

/** GET JSON → { ok, status, data }. Nunca lança: erro de rede vira { ok:false, status:0 }. */
export async function pfGet(what, project, params = {}, signal) {
  try {
    const r = await fetch(`/api/pf/${what}?${qs({ project, ...params, t: T })}`, { signal, cache: 'no-store' })
    let data = null
    try { data = await r.json() } catch { data = null }
    return { ok: r.ok, status: r.status, data }
  } catch (e) {
    if (e?.name === 'AbortError') return { ok: false, status: -1, data: null, aborted: true }
    return { ok: false, status: 0, data: { error: 'Sem conexão com o Órbita' } }
  }
}

export async function pfPost(what, body) {
  try {
    const r = await fetch(`/api/pf/${what}?${qs({ t: T })}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
    let data = null
    try { data = await r.json() } catch { data = null }
    return { ok: r.ok, status: r.status, data }
  } catch {
    return { ok: false, status: 0, data: { error: 'Sem conexão com o Órbita' } }
  }
}

// ── cache de existência/tamanho (lista "Arquivos gerados", links de caminho) ──
const infoCache = new Map()   // `${project}|${rel}` -> Promise<{ok,status,data}>

export function pfInfoCached(project, rel) {
  const k = `${project}|${rel}`
  if (!infoCache.has(k)) {
    const p = pfGet('info', project, { path: rel }).then(r => {
      if (!r.ok && r.status === 0) infoCache.delete(k)        // erro de rede: tenta de novo depois
      return r
    })
    infoCache.set(k, p)
  }
  return infoCache.get(k)
}

export function pfInfoForget(project, rel) { infoCache.delete(`${project}|${rel}`) }

/**
 * Resolve um caminho citado pelo Claude: tenta como está; se for só o nome (ex.: "n3.png")
 * e não existir ali, procura pelo nome no projeto e usa se houver exatamente um.
 * Devolve { rel, info } ou null.
 */
export async function pfResolve(project, rel) {
  const r = await pfInfoCached(project, rel)
  if (r.ok) return { rel: r.data.rel || rel, info: r.data }
  if (r.status === 404) {
    const name = rel.split('/').pop()
    const s = await pfGet('search', project, { q: name })
    const hits = (s.data?.items || []).filter(i => !i.dir && i.name.toLowerCase() === name.toLowerCase())
    if (hits.length === 1) {
      const r2 = await pfInfoCached(project, hits[0].rel)
      if (r2.ok) return { rel: hits[0].rel, info: r2.data }
    }
  }
  return null
}
