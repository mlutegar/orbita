import React, { useState, useEffect, useRef, useCallback } from 'react'
import Icon from '../Icon'
import { pfGet } from './filesApi'
import { iconForKind, humanSize, dirName, kindOf } from '../../utils/fileKinds'

const REFRESH_MS = 6000

function useDebounced(value, ms) {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}

/** Árvore de pastas do projeto (carrega uma pasta por vez), busca por nome e "mostrar ocultos". */
export default function FileTree({ project, selected, onOpen, active }) {
  const storeKey = `pfTree:${project}`
  const [dirs, setDirs] = useState({})                // rel -> { items, error, loading }
  const [open, setOpen] = useState(() => {
    try { return new Set(JSON.parse(localStorage.getItem(storeKey) || '[""]')) } catch { return new Set(['']) }
  })
  const [hidden, setHidden] = useState(false)
  const [q, setQ] = useState('')
  const dq = useDebounced(q.trim(), 250)
  const [results, setResults] = useState(null)        // null = sem busca
  const [searching, setSearching] = useState(false)
  const openRef = useRef(open); openRef.current = open
  const hiddenRef = useRef(hidden); hiddenRef.current = hidden

  useEffect(() => { try { localStorage.setItem(storeKey, JSON.stringify([...open])) } catch { /* sem storage */ } }, [open, storeKey])

  const loadDir = useCallback(async (rel, quiet) => {
    if (!quiet) setDirs(d => ({ ...d, [rel]: { ...(d[rel] || {}), loading: true } }))
    const r = await pfGet('tree', project, { dir: rel, hidden: hiddenRef.current })
    setDirs(d => ({ ...d, [rel]: r.ok ? { items: r.data.items, truncated: r.data.truncated } : { items: d[rel]?.items || [], error: r.data?.error || 'Erro ao listar', status: r.status } }))
  }, [project])

  // carga inicial + ao mudar "ocultos"
  useEffect(() => {
    setDirs({})
    openRef.current.forEach(rel => loadDir(rel))
    if (!openRef.current.has('')) loadDir('')
  }, [project, hidden, loadDir])

  // a árvore acompanha o que o Claude cria/apaga
  useEffect(() => {
    if (!active) return undefined
    const id = setInterval(() => {
      if (document.visibilityState === 'hidden') return
      openRef.current.forEach(rel => loadDir(rel, true))
    }, REFRESH_MS)
    return () => clearInterval(id)
  }, [active, loadDir])

  // abre as pastas ancestrais do arquivo selecionado
  useEffect(() => {
    if (!selected) return
    const parts = dirName(selected).split('/').filter(Boolean)
    const need = []
    let acc = ''
    for (const p of parts) { acc = acc ? `${acc}/${p}` : p; need.push(acc) }
    const missing = need.filter(n => !openRef.current.has(n))
    if (missing.length) {
      setOpen(o => new Set([...o, ...missing]))
      missing.forEach(n => loadDir(n))
    }
  }, [selected, loadDir])

  useEffect(() => {
    let dead = false
    if (!dq) { setResults(null); return undefined }
    setSearching(true)
    pfGet('search', project, { q: dq, hidden }).then(r => {
      if (dead) return
      setSearching(false)
      setResults(r.ok ? r.data : { items: [], error: r.data?.error })
    })
    return () => { dead = true }
  }, [dq, project, hidden])

  function toggle(rel) {
    setOpen(o => {
      const n = new Set(o)
      if (n.has(rel)) n.delete(rel)
      else { n.add(rel); if (!dirs[rel]?.items) loadDir(rel) }
      return n
    })
  }

  function renderDir(rel, depth) {
    const d = dirs[rel]
    if (!d) return null
    if (d.error && !d.items?.length) return <div className="pf-tree-msg" style={{ paddingLeft: 10 + depth * 14 }}>{d.error}</div>
    return (d.items || []).map(it => {
      if (it.dir) {
        const isOpen = open.has(it.rel)
        return (
          <React.Fragment key={it.rel}>
            <button className="pf-row dir" style={{ paddingLeft: 8 + depth * 14 }} onClick={() => toggle(it.rel)} aria-expanded={isOpen} data-rel={it.rel}>
              <span className="pf-chev"><Icon name={isOpen ? 'chevron-down' : 'chevron-right'} /></span>
              <Icon name={isOpen ? 'folder-open' : 'folder'} />
              <span className="pf-name">{it.name}</span>
            </button>
            {isOpen && (dirs[it.rel]?.loading && !dirs[it.rel]?.items ? <div className="pf-tree-msg" style={{ paddingLeft: 28 + depth * 14 }}>…</div> : renderDir(it.rel, depth + 1))}
          </React.Fragment>
        )
      }
      return (
        <button key={it.rel} className={'pf-row file' + (selected === it.rel ? ' sel' : '')} style={{ paddingLeft: 8 + depth * 14 }}
          onClick={() => onOpen(it.rel)} data-rel={it.rel} title={it.rel}>
          <span className="pf-chev" />
          <Icon name={iconForKind(it.kind || kindOf(it.name))} />
          <span className="pf-name">{it.name}</span>
          <span className="pf-size">{humanSize(it.size)}</span>
        </button>
      )
    })
  }

  const root = dirs['']
  return (
    <div className="pf-tree" data-testid="file-tree">
      <div className="pf-tree-head">
        <div className="pf-search">
          <Icon name="search" />
          <input value={q} onChange={e => setQ(e.target.value)} placeholder="Buscar arquivo por nome…" aria-label="Buscar arquivo por nome" data-testid="tree-search" />
          {q && <button className="pf-clear" onClick={() => setQ('')} aria-label="Limpar busca"><Icon name="x" /></button>}
        </div>
        <button className={'pf-btn' + (hidden ? ' on' : '')} onClick={() => setHidden(h => !h)} title={hidden ? 'Ocultar .git, node_modules, venv…' : 'Mostrar ocultos (.git, node_modules, venv…)'} aria-label="Mostrar ocultos" aria-pressed={hidden}>
          <Icon name={hidden ? 'eye' : 'eye-off'} />
        </button>
        <button className="pf-btn" onClick={() => { openRef.current.forEach(rel => loadDir(rel)) }} title="Atualizar" aria-label="Atualizar"><Icon name="refresh" /></button>
      </div>
      <div className="pf-tree-scroll">
        {results ? (
          <>
            {searching && <div className="pf-tree-msg">Buscando…</div>}
            {!searching && !results.items?.length && <div className="pf-tree-msg" data-testid="no-results">Nenhum arquivo com “{dq}”</div>}
            {(results.items || []).map(it => (
              <button key={it.rel} className={'pf-row file' + (selected === it.rel ? ' sel' : '')} style={{ paddingLeft: 10 }}
                onClick={() => (it.dir ? (setQ(''), setOpen(o => new Set([...o, it.rel])), loadDir(it.rel)) : onOpen(it.rel))} data-rel={it.rel} title={it.rel}>
                <Icon name={iconForKind(it.kind || kindOf(it.name), it.dir)} />
                <span className="pf-name">{it.name}</span>
                <span className="pf-folder">{dirName(it.rel)}</span>
              </button>
            ))}
            {results.truncated && <div className="pf-tree-msg">Mostrando os primeiros resultados. Refine a busca.</div>}
          </>
        ) : !root ? (
          <div className="pf-tree-msg">Carregando…</div>
        ) : (
          <>
            {renderDir('', 0)}
            {root.items && !root.items.length && !root.error && <div className="pf-tree-msg">Pasta vazia</div>}
            {root.truncated && <div className="pf-tree-msg">Lista cortada: muitos arquivos nesta pasta.</div>}
          </>
        )}
      </div>
    </div>
  )
}
