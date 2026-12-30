// P10.1.42 — visualizador em tela cheia (somente leitura). Imagem: zoom (botões, roda, pinça, toque duplo), deslizar para a
// anterior/próxima e toque para esconder os controles. Texto/Markdown/CSV/PDF reaproveitam os visualizadores do P45.
import React, { useState, useEffect, useRef, useCallback, lazy, Suspense } from 'react'
import { createPortal } from 'react-dom'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import { copyToClipboard } from '../../utils/clipboard'
import { humanSize, iconForKind, kindOf } from '../../utils/fileKinds'
import { CodeView, CsvTable, MarkdownView } from '../files/TextViewers'
import { arqUrl, arqGet } from './arqApi'
import { fmtDate, absPath } from './arqFormat'

const PdfViewer = lazy(() => import('../files/PdfViewer'))
const MAX_ZOOM = 8

export default function ArqViewer({ item, images, roots, onSelect, onClose }) {
  const { state, dispatch } = useApp()
  const root = roots.find(r => r.id === item.root)
  const abs = absPath(root, item.rel)
  const idx = item.image ? images.findIndex(i => i.root === item.root && i.rel === item.rel) : -1
  const [bare, setBare] = useState(false)          // controles escondidos (tela cheia no celular)
  const [sharing, setSharing] = useState(false)
  const boxRef = useRef(null)

  const step = useCallback((d) => {
    if (idx < 0 || images.length < 2) return
    onSelect(images[(idx + d + images.length) % images.length])
  }, [idx, images, onSelect])

  useEffect(() => {
    function onKey(e) {
      if (e.key === 'Escape') onClose()
      else if (e.key === 'ArrowLeft') step(-1)
      else if (e.key === 'ArrowRight') step(1)
      else return
      e.stopPropagation()
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [step, onClose])
  useEffect(() => { boxRef.current?.focus() }, [])

  const flash = (text, kind = 'ok') => dispatch({ type: 'SET_FLASH', flash: { text, kind } })
  async function copyPath() {
    const ok = await copyToClipboard(abs)
    flash(ok ? 'Caminho copiado' : 'Falha ao copiar', ok ? 'ok' : 'err')
  }

  const rawUrl = arqUrl('raw', { root: item.root, path: item.rel, v: Math.floor(item.mtime) })
  const dlUrl = arqUrl('raw', { root: item.root, path: item.rel, dl: true })
  // no celular (contexto seguro) abre a folha de compartilhamento; nos demais casos é um download comum
  const canShare = typeof navigator.canShare === 'function' && window.matchMedia('(pointer: coarse)').matches
  async function share() {
    setSharing(true)
    try {
      const r = await fetch(rawUrl)
      if (!r.ok) throw new Error('http')
      const blob = await r.blob()
      const file = new File([blob], item.name, { type: blob.type })
      if (!navigator.canShare({ files: [file] })) { window.location.assign(dlUrl); return }
      await navigator.share({ files: [file], title: item.name })
    } catch (e) {
      if (e?.name !== 'AbortError') flash('Não deu para compartilhar; use Baixar', 'err')
    } finally { setSharing(false) }
  }

  return createPortal(
    <div className={'arq-viewer' + (bare ? ' bare' : '')} role="dialog" aria-modal="true" aria-label={item.name} data-testid="arq-viewer" ref={boxRef} tabIndex={-1}>
      <div className="arq-vhead">
        <button type="button" className="arq-btn" onClick={onClose} aria-label="Fechar" data-testid="arq-close"><Icon name="chevron-left" /></button>
        <div className="arq-vtitle" title={abs}>
          <span className="arq-vname">{item.name}</span>
          <span className="arq-vmeta">{item.size == null ? '' : `${humanSize(item.size)} · ${fmtDate(item.mtime)}`}{idx >= 0 && images.length > 1 ? ` · ${idx + 1} de ${images.length}` : ''}</span>
        </div>
        <button type="button" className="arq-btn" onClick={copyPath} title="Copiar caminho" aria-label="Copiar caminho" data-testid="arq-copy"><Icon name="link" /></button>
        <a className="arq-btn" href={dlUrl} download={item.name} title="Baixar" aria-label="Baixar" data-testid="arq-download"><Icon name="download" /></a>
        {canShare && (
          <button type="button" className="arq-btn" onClick={share} disabled={sharing} title="Compartilhar" aria-label="Compartilhar" data-testid="arq-share"><Icon name="external" /></button>
        )}
      </div>
      <div className="arq-vbody">
        {item.image
          ? <ZoomImage key={item.root + item.rel} src={rawUrl} alt={item.name} onStep={step} onTap={() => setBare(b => !b)} many={images.length > 1} />
          : <Document key={item.root + item.rel} item={item} dark={state.theme !== 'light'} rawUrl={rawUrl} dlUrl={dlUrl}
              onOpenRel={(rel) => onSelect({ root: item.root, rel, name: rel.split('/').pop(), image: kindOf(rel) === 'image', mtime: 0, size: null })} />}
      </div>
    </div>,
    document.body,
  )
}

function ZoomImage({ src, alt, onStep, onTap, many }) {
  const [view, setView] = useState({ z: 1, x: 0, y: 0 })     // z=1: ajustada à tela
  const [failed, setFailed] = useState(false)
  const stage = useRef(null)
  const pointers = useRef(new Map())
  const gesture = useRef(null)
  const lastTap = useRef(0)
  const tapTimer = useRef(null)
  useEffect(() => () => clearTimeout(tapTimer.current), [])

  const clamp = useCallback((v) => {
    const el = stage.current
    const z = Math.min(MAX_ZOOM, Math.max(1, v.z))
    if (!el || z === 1) return { z, x: 0, y: 0 }
    const mx = (el.clientWidth * (z - 1)) / 2, my = (el.clientHeight * (z - 1)) / 2
    return { z, x: Math.min(mx, Math.max(-mx, v.x)), y: Math.min(my, Math.max(-my, v.y)) }
  }, [])
  const zoomBy = (f) => setView(v => clamp({ z: v.z * f, x: v.x * f, y: v.y * f }))

  // roda do mouse: listener não passivo, para não rolar a página por trás
  useEffect(() => {
    const el = stage.current
    if (!el) return
    const wheel = (e) => { e.preventDefault(); const f = e.deltaY < 0 ? 1.2 : 1 / 1.2; setView(v => clamp({ z: v.z * f, x: v.x * f, y: v.y * f })) }
    el.addEventListener('wheel', wheel, { passive: false })
    return () => el.removeEventListener('wheel', wheel)
  }, [clamp])

  const dist = () => { const [a, b] = [...pointers.current.values()]; return Math.hypot(a.x - b.x, a.y - b.y) }
  function down(e) {
    e.currentTarget.setPointerCapture?.(e.pointerId)
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    if (pointers.current.size === 1) gesture.current = { sx: e.clientX, sy: e.clientY, from: view, moved: false, pinch: 0 }
    else if (pointers.current.size === 2) gesture.current = { ...gesture.current, pinch: dist(), from: view, moved: true }
  }
  function move(e) {
    if (!pointers.current.has(e.pointerId)) return
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    const g = gesture.current
    if (pointers.current.size === 2 && g.pinch) { setView(clamp({ ...g.from, z: g.from.z * (dist() / g.pinch) })); return }
    if (g.pinch) return
    const dx = e.clientX - g.sx, dy = e.clientY - g.sy
    if (Math.abs(dx) > 8 || Math.abs(dy) > 8) g.moved = true
    if (g.from.z > 1) setView(clamp({ z: g.from.z, x: g.from.x + dx, y: g.from.y + dy }))
  }
  function up(e) {
    if (!pointers.current.delete(e.pointerId)) return
    const g = gesture.current
    if (pointers.current.size || !g) return
    const dx = e.clientX - g.sx, dy = e.clientY - g.sy
    if (e.type === 'pointercancel' || g.pinch) return
    if (g.from.z === 1 && Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.4) { onStep(dx > 0 ? -1 : 1); return }
    if (g.moved) return
    const now = Date.now()
    clearTimeout(tapTimer.current)
    if (now - lastTap.current < 300) { lastTap.current = 0; setView(v => (v.z > 1 ? { z: 1, x: 0, y: 0 } : { z: 2.5, x: 0, y: 0 })) }
    else { lastTap.current = now; tapTimer.current = setTimeout(onTap, 300) }
  }

  return (
    <div className="arq-img">
      <div className="arq-stage" ref={stage} data-testid="arq-stage" data-zoom={view.z.toFixed(2)}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        {failed
          ? <div className="arq-empty"><Icon name="image" size="lg" /><div>Não foi possível exibir esta imagem</div></div>
          : <img src={src} alt={alt} draggable={false} onError={() => setFailed(true)} style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.z})` }} />}
      </div>
      {many && <button type="button" className="arq-nav prev" onClick={() => onStep(-1)} aria-label="Imagem anterior" data-testid="arq-prev"><Icon name="chevron-left" /></button>}
      {many && <button type="button" className="arq-nav next" onClick={() => onStep(1)} aria-label="Próxima imagem" data-testid="arq-next"><Icon name="chevron-right" /></button>}
      <div className="arq-zoom">
        <button type="button" className="arq-btn" onClick={() => zoomBy(1 / 1.5)} aria-label="Diminuir zoom">−</button>
        <button type="button" className="arq-btn arq-zpct" onClick={() => setView({ z: 1, x: 0, y: 0 })} title="Ajustar à tela" data-testid="arq-zoom-pct">{Math.round(view.z * 100)}%</button>
        <button type="button" className="arq-btn" onClick={() => zoomBy(1.5)} aria-label="Aumentar zoom" data-testid="arq-zoom-in">+</button>
      </div>
    </div>
  )
}

/** Não-imagem: metadados do servidor e o visualizador do tipo. Sem recarga automática. */
function Document({ item, dark, rawUrl, dlUrl, onOpenRel }) {
  const [info, setInfo] = useState(null)
  const [text, setText] = useState('')
  const [next, setNext] = useState(null)
  const [fmt, setFmt] = useState('')              // documento Office: 'markdown' | 'text'
  const [busy, setBusy] = useState(true)
  const [err, setErr] = useState('')

  const load = useCallback(async (offset, length) => {
    setBusy(true)
    const r = await arqGet('text', { root: item.root, path: item.rel, offset, length })
    setBusy(false)
    if (!r.ok) { setErr(r.data?.error || 'Não foi possível ler o arquivo'); return }
    setText(prev => (offset ? prev + r.data.text : r.data.text))
    setNext(r.data.next)
    setFmt(r.data.fmt || '')
  }, [item.root, item.rel])

  useEffect(() => {
    let dead = false
    arqGet('info', { root: item.root, path: item.rel }).then(r => {
      if (dead) return
      if (!r.ok) { setErr(r.data?.error || 'Não foi possível abrir'); setBusy(false); return }
      setInfo(r.data)
      const readable = (r.data.text && r.data.mode !== 'download') || r.data.kind === 'office'
      if (readable) load(0, r.data.mode === 'chunked' ? r.data.chunk : undefined)
      else setBusy(false)
    })
    return () => { dead = true }
  }, [item.root, item.rel, load])

  if (err) return <div className="arq-empty" data-testid="arq-error"><Icon name="warn" size="lg" /><div>{err}</div></div>
  if (!info || (busy && !text)) return <div className="arq-empty"><Icon name="working" /> Abrindo…</div>

  const kind = info.kind
  if (kind === 'pdf') {
    return <Suspense fallback={<div className="arq-empty">Carregando visualizador…</div>}><PdfViewer project="" rel={item.rel} version={info.mtime} src={rawUrl} /></Suspense>
  }
  if ((info.text && info.mode !== 'download') || kind === 'office') {
    return (
      <div className="arq-doc">
        {kind === 'markdown' || (kind === 'office' && fmt === 'markdown')
          ? <MarkdownView text={text} rel={item.rel} onOpenRel={onOpenRel}
              urlFor={(rel) => arqUrl('raw', { root: item.root, path: rel })} />
          : kind === 'csv' ? <CsvTable text={text} truncatedTail={next != null} />
            : <CodeView text={text} name={item.name} wrap dark={dark} plain={info.size > info.full_max} />}
        {next != null && <button type="button" className="arq-more" disabled={busy} onClick={() => load(next, info.chunk)}>{busy ? 'Carregando…' : 'Carregar mais'}</button>}
      </div>
    )
  }
  return (
    <div className="arq-empty" data-testid="arq-other">
      <Icon name={iconForKind(kind)} size="lg" />
      <div>{item.name}</div>
      <div>Sem pré-visualização para este arquivo.</div>
      <a className="arq-cta" href={dlUrl} download={item.name}><Icon name="download" /> Baixar</a>
    </div>
  )
}
