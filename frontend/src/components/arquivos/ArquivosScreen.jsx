// P10.1.42 — tela do modo Arquivos. Somente leitura. Sem polling: consulta ao abrir, ao trocar de pasta/filtro/busca e em "Atualizar".
import React, { useState, useEffect, useRef, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import useIsMobile from '../../hooks/useIsMobile'
import FolderBrowserModal from '../FolderBrowserModal'
import { humanSize, iconForKind } from '../../utils/fileKinds'
import { arqGet, arqUrl } from './arqApi'
import { useArq, arqSet, loadRoots, openRecent, openFolder, addRoot } from './arqStore'
import { fmtDate, absPath } from './arqFormat'
import ArqViewer from './ArqViewer'
import './arquivos.css'

const TYPES = [['images', 'Imagens'], ['docs', 'Documentos'], ['all', 'Todos']]
const PAGE = 120
const LIMIT_LABEL = { tempo: 'tempo', quantidade: 'quantidade de arquivos', profundidade: 'profundidade de pastas', resultados: 'número de resultados' }
const keyOf = (i) => `${i.root}/${i.rel}`

export default function ArquivosScreen({ active }) {
  const { dispatch } = useApp()
  const isMobile = useIsMobile()
  const arq = useArq()
  const { view, root, dir, recentType, browseType, roots, picking } = arq
  const type = view === 'recent' ? recentType : browseType
  const [query, setQuery] = useState(arq.q)
  const [data, setData] = useState({ key: '', items: [], partial: false, limits: [], error: '' })
  const [loading, setLoading] = useState(false)
  const [tick, setTick] = useState(0)
  const [shown, setShown] = useState(PAGE)
  const [open, setOpen] = useState(null)
  const abort = useRef(null)

  useEffect(() => { setQuery(arq.q) }, [arq.q])
  useEffect(() => {
    if (query === arq.q) return
    const id = setTimeout(() => arqSet({ q: query }), 350)
    return () => clearTimeout(id)
  }, [query, arq.q])

  const reqKey = JSON.stringify([view, root, dir, type, arq.q])
  useEffect(() => {
    if (!active) return
    abort.current?.abort()
    const ac = new AbortController()
    abort.current = ac
    setLoading(true)
    const q = arq.q.trim()
    const req = q ? ['search', view === 'browse' ? { root, dir, q, type } : { q, type }]
      : view === 'browse' ? ['list', { root, dir, type }] : ['recent', { type }]
    arqGet(req[0], req[1], ac.signal).then(r => {
      if (r.aborted) return
      setLoading(false)
      setData(r.ok
        ? { key: reqKey, items: r.data.items || [], partial: !!r.data.partial, limits: r.data.limits || [], error: '' }
        : { key: reqKey, items: [], partial: false, limits: [], error: r.data?.error || 'Não foi possível listar' })
    })
    return () => ac.abort()
  }, [active, reqKey, tick])   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (active) loadRoots() }, [active, tick])
  useEffect(() => { setShown(PAGE) }, [reqKey])

  const closePicker = useCallback(() => arqSet({ picking: false }), [])
  async function onAdd(path) {
    const err = await addRoot(path)
    if (err) dispatch({ type: 'SET_FLASH', flash: { text: err, kind: 'err', duration: 6000 } })
  }

  const current = roots?.find(r => r.id === root)
  const crumbs = view === 'browse' && current ? [{ name: current.name, dir: '' }, ...dir.split('/').filter(Boolean).map((name, i, all) => ({ name, dir: all.slice(0, i + 1).join('/') }))] : []
  const fresh = data.key === reqKey
  const items = fresh ? data.items : []
  const visible = items.slice(0, shown)
  const folders = visible.filter(i => i.dir)
  const images = visible.filter(i => !i.dir && i.image)
  const others = visible.filter(i => !i.dir && !i.image)
  const rootName = (id) => roots?.find(r => r.id === id)?.name || ''
  const where = (i) => {
    const parent = i.rel.includes('/') ? i.rel.slice(0, i.rel.lastIndexOf('/')) : ''
    return view === 'browse' && !arq.q ? '' : [rootName(i.root), parent].filter(Boolean).join(' / ')
  }
  const activate = (i) => (i.dir ? openFolder(i.root, i.rel) : setOpen(i))

  return (
    <div className={'scr arq' + (active ? ' on' : '')} id="arquivos" data-testid="arquivos-screen">
      <div className="arq-head">
        {isMobile && <button type="button" className="arq-btn" data-testid="arq-drawer" onClick={() => dispatch({ type: 'SIDEBAR_TOGGLE' })} aria-label="Abrir menu"><Icon name="menu" /></button>}
        <div className="arq-crumbs" aria-label="Caminho">
          {view === 'recent' ? <strong>Recentes</strong> : crumbs.map((c, i) => (
            <React.Fragment key={c.dir}>
              {i > 0 && <span className="arq-sep">›</span>}
              <button type="button" className="arq-crumb" disabled={i === crumbs.length - 1} onClick={() => openFolder(root, c.dir)}>{c.name}</button>
            </React.Fragment>
          ))}
        </div>
        <button type="button" className="arq-btn" onClick={() => setTick(t => t + 1)} title="Atualizar" aria-label="Atualizar" data-testid="arq-refresh"><Icon name="refresh" /></button>
      </div>

      {isMobile && (
        <div className="arq-roots" data-testid="arq-roots">
          <button type="button" className={'arq-chip' + (view === 'recent' ? ' on' : '')} onClick={openRecent}>Recentes</button>
          {(roots || []).map(r => (
            <button key={r.id} type="button" className={'arq-chip' + (view === 'browse' && root === r.id ? ' on' : '')} onClick={() => openFolder(r.id)}>{r.name}</button>
          ))}
          <button type="button" className="arq-chip" data-testid="arq-add-chip" onClick={() => arqSet({ picking: true })}>+ Pasta</button>
        </div>
      )}

      <div className="arq-tools">
        <input type="search" className="arq-search" value={query} onChange={e => setQuery(e.target.value)} data-testid="arq-search"
          placeholder={view === 'recent' ? 'Buscar por nome em todas as pastas' : 'Buscar por nome nesta pasta'} aria-label="Buscar por nome" enterKeyHint="search" />
        <div className="arq-types" role="group" aria-label="Tipo de arquivo">
          {TYPES.map(([id, label]) => (
            <button key={id} type="button" className={'arq-chip' + (type === id ? ' on' : '')} aria-pressed={type === id} data-testid={`arq-type-${id}`}
              onClick={() => arqSet(view === 'recent' ? { recentType: id } : { browseType: id })}>{label}</button>
          ))}
        </div>
      </div>

      <div className="arq-body" data-testid="arq-body">
        {fresh && data.partial && (
          <div className="arq-partial" data-testid="arq-partial">
            Busca parcial: limite de {data.limits.map(l => LIMIT_LABEL[l] || l).join(', ') || 'itens'} atingido. Abra uma pasta ou refine o nome.
          </div>
        )}
        {loading && !items.length && <div className="arq-empty"><Icon name="working" /> Carregando…</div>}
        {fresh && data.error && <div className="arq-empty" data-testid="arq-error"><Icon name="warn" size="lg" /><div>{data.error}</div></div>}
        {fresh && !loading && !data.error && !items.length && (
          <div className="arq-empty" data-testid="arq-nothing">
            <Icon name="folder-open" size="lg" />
            <div>{roots && !roots.length ? 'Adicione uma pasta para começar.' : arq.q ? 'Nada encontrado.' : 'Nenhum arquivo deste tipo aqui.'}</div>
            {roots && !roots.length && <button type="button" className="arq-cta" onClick={() => arqSet({ picking: true })}>Adicionar pasta…</button>}
          </div>
        )}

        {folders.length > 0 && <div className="arq-list">{folders.map(i => <Row key={keyOf(i)} item={i} where={where(i)} onOpen={activate} />)}</div>}
        {images.length > 0 && (
          <div className="arq-grid" data-testid="arq-grid">
            {images.map(i => (
              <button key={keyOf(i)} type="button" className="arq-tile" onClick={() => setOpen(i)} title={absPath(roots?.find(r => r.id === i.root), i.rel)} data-testid="arq-tile">
                <Thumb item={i} />
                <span className="arq-tile-name">{i.name}</span>
                <span className="arq-tile-meta">{fmtDate(i.mtime)}</span>
              </button>
            ))}
          </div>
        )}
        {others.length > 0 && <div className="arq-list" data-testid="arq-list">{others.map(i => <Row key={keyOf(i)} item={i} where={where(i)} onOpen={activate} />)}</div>}
        {items.length > shown && <button type="button" className="arq-more" onClick={() => setShown(s => s + PAGE)}>Mostrar mais ({shown} de {items.length})</button>}
      </div>

      {active && open && (
        <ArqViewer item={open} images={items.filter(i => !i.dir && i.image)} roots={roots || []} onSelect={setOpen} onClose={() => setOpen(null)} />
      )}
      {active && picking && createPortal(
        <FolderBrowserModal mode="root" title="Adicionar pasta ao modo Arquivos" onAddRoot={onAdd} onClose={closePicker} />,
        document.body,
      )}
    </div>
  )
}

function Row({ item, where, onOpen }) {
  return (
    <button type="button" className="arq-row" onClick={() => onOpen(item)} data-testid={item.dir ? 'arq-folder' : 'arq-file'}>
      <Icon name={iconForKind(item.kind, item.dir)} />
      <span className="arq-row-main">
        <span className="arq-row-name">{item.name}</span>
        {where && <span className="arq-row-where">{where}</span>}
      </span>
      <span className="arq-row-meta">{fmtDate(item.mtime)}</span>
      <span className="arq-row-meta arq-row-size">{item.dir ? '' : humanSize(item.size)}</span>
    </button>
  )
}

function Thumb({ item }) {
  const [failed, setFailed] = useState(false)
  return (
    <span className="arq-thumb">
      {failed ? <Icon name="image" size="lg" />
        : <img src={arqUrl('thumb', { root: item.root, path: item.rel, v: Math.floor(item.mtime) })} alt="" loading="lazy" decoding="async" onError={() => setFailed(true)} />}
    </span>
  )
}
