import React, { useState, useEffect, useRef, useCallback, lazy, Suspense } from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import { copyToClipboard } from '../../utils/clipboard'
import { baseName, humanSize, iconForKind, normPath } from '../../utils/fileKinds'
import { pfUrl, pfGet, pfPost, pfInfoForget } from './filesApi'
import ImageViewer from './ImageViewer'
import { CodeView, CsvTable, MarkdownView, HtmlPreview } from './TextViewers'

const PdfViewer = lazy(() => import('./PdfViewer'))
const POLL_MS = 3000

function fmtDate(sec) {
  try { return new Date(sec * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '' }
}

/** Visualizador de UM arquivo: metadados, ações, recarga automática e o viewer do tipo. */
export default function FileViewer({ project, rel, onOpenRel, onNavigate, onMention }) {
  const { state, dispatch } = useApp()
  const dark = state.theme !== 'light'
  const [info, setInfo] = useState(null)
  const [err, setErr] = useState(null)               // { status, message }
  const [version, setVersion] = useState(0)          // muda quando o arquivo é reescrito
  const [text, setText] = useState('')
  const [next, setNext] = useState(null)             // offset da próxima parte (null = tudo carregado)
  const [loadingText, setLoadingText] = useState(false)
  const [textErr, setTextErr] = useState('')
  const [wrap, setWrap] = useState(false)
  const [asSource, setAsSource] = useState(false)    // markdown/csv/html: alterna fonte
  const [flash, setFlash] = useState('')
  const [copied, setCopied] = useState('')
  const sigRef = useRef('')
  const loadedEnd = useRef(0)

  const absPath = `${normPath(project)}/${rel}`
  const name = baseName(rel)

  // ── metadados + vigia de mudança (o Claude pode reescrever o arquivo aberto) ──
  const fetchInfo = useCallback(async (initial) => {
    const r = await pfGet('info', project, { path: rel })
    if (!r.ok) {
      if (r.aborted) return
      if (r.status === 404 && !initial && sigRef.current) { setErr({ status: 404, message: 'Este arquivo foi removido.' }); return }
      if (initial || r.status === 404 || r.status === 403) setErr({ status: r.status, message: r.data?.error || 'Não foi possível abrir' })
      return
    }
    const d = r.data
    const sig = `${d.mtime}|${d.size}`
    setErr(null)
    if (!sigRef.current) { sigRef.current = sig; setInfo(d); return }
    if (sig !== sigRef.current) {
      sigRef.current = sig
      pfInfoForget(project, rel)
      setInfo(d)
      setVersion(v => v + 1)
      setFlash('Arquivo atualizado')
      setTimeout(() => setFlash(''), 2500)
    }
  }, [project, rel])

  useEffect(() => {
    sigRef.current = ''; loadedEnd.current = 0
    setInfo(null); setErr(null); setText(''); setNext(null); setTextErr(''); setAsSource(false); setVersion(0)
    fetchInfo(true)
  }, [project, rel, fetchInfo])

  useEffect(() => {
    const id = setInterval(() => { if (document.visibilityState !== 'hidden') fetchInfo(false) }, POLL_MS)
    return () => clearInterval(id)
  }, [fetchInfo])

  // ── texto (inteiro até 5 MB; em partes acima disso) ──
  const loadText = useCallback(async (offset, length, append) => {
    setLoadingText(true); setTextErr('')
    const r = await pfGet('text', project, { path: rel, offset, length })
    setLoadingText(false)
    if (!r.ok) { setTextErr(r.data?.error || 'Não foi possível ler o arquivo'); return }
    setText(prev => (append ? prev + r.data.text : r.data.text))
    setNext(r.data.next)
    loadedEnd.current = r.data.next == null ? r.data.size : r.data.next
  }, [project, rel])

  useEffect(() => {
    if (!info || !info.text || info.mode === 'download') return
    const want = Math.max(loadedEnd.current, info.mode === 'full' ? info.full_max : info.chunk)
    loadText(0, Math.min(want, info.full_max), false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [info?.rel, version, info?.mode])

  async function copy(what, value) {
    const ok = await copyToClipboard(value)
    setCopied(ok ? what : '')
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? (what === 'path' ? 'Caminho copiado' : 'Conteúdo copiado') : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
    setTimeout(() => setCopied(''), 1500)
  }

  async function desktop(action) {
    const r = await pfPost('desktop', { project, path: rel, action })
    if (!r.ok) dispatch({ type: 'SET_FLASH', flash: { text: r.data?.error || 'Não foi possível abrir no computador', kind: 'err' } })
  }

  if (err) {
    return (
      <div className="pf-empty" data-testid="file-error">
        <Icon name={err.status === 403 ? 'lock' : 'warn'} size="lg" />
        <div className="pf-empty-title">{err.status === 403 ? 'Acesso bloqueado' : err.status === 404 ? 'Arquivo não encontrado' : 'Erro'}</div>
        <div className="pf-empty-sub">{err.status === 403 ? 'Só é possível abrir arquivos dentro da pasta do projeto.' : err.message}</div>
        <div className="pf-empty-sub pf-mono">{rel}</div>
      </div>
    )
  }
  if (!info) return <div className="pf-empty"><Icon name="working" /> Abrindo…</div>

  const kind = info.kind
  const dl = pfUrl('raw', project, rel, { dl: true })
  const isText = info.text && info.mode !== 'download'
  const canSource = kind === 'markdown' || kind === 'csv' || kind === 'html'
  const wide = info.size > info.full_max

  let body
  if (kind === 'image') body = <ImageViewer project={project} rel={rel} version={version} onNavigate={onNavigate} />
  else if (kind === 'pdf') body = <Suspense fallback={<div className="pf-empty"><Icon name="working" /> Carregando visualizador…</div>}><PdfViewer project={project} rel={rel} version={version} /></Suspense>
  else if (kind === 'video') body = <div className="pf-media"><video key={version} controls playsInline preload="metadata" src={pfUrl('raw', project, rel, { v: version })} data-testid="video" /></div>
  else if (kind === 'audio') body = <div className="pf-media"><div className="pf-media-card"><Icon name="play" size="lg" /><div className="pf-media-name">{name}</div><audio key={version} controls preload="metadata" src={pfUrl('raw', project, rel, { v: version })} data-testid="audio" /></div></div>
  else if (info.text && info.mode === 'download') {
    body = <OtherCard info={info} dl={dl} desktop={desktop} reason={`Arquivo de texto grande demais para visualizar (${humanSize(info.size)}; limite ${humanSize(info.hard_max)}). Baixe para abrir.`} />
  } else if (isText) {
    if (textErr) body = <div className="pf-empty"><Icon name="warn" size="lg" /><div>{textErr}</div></div>
    else if (!text && loadingText) body = <div className="pf-empty"><Icon name="working" /> Carregando…</div>
    else if (kind === 'markdown' && !asSource) body = <MarkdownView text={text} project={project} rel={rel} onOpenRel={onOpenRel} />
    else if (kind === 'csv' && !asSource) body = <CsvTable text={text} truncatedTail={next != null} />
    else if (kind === 'html' && !asSource) body = <HtmlPreview project={project} rel={rel} version={version} />
    else body = <CodeView text={text} name={name} wrap={wrap} dark={dark} plain={wide} />
  } else {
    body = <OtherCard info={info} dl={dl} desktop={desktop} />
  }

  const loadedPct = info.size ? Math.min(100, Math.round(((next == null ? info.size : next) / info.size) * 100)) : 100

  return (
    <div className="pf-viewer" data-kind={kind} data-testid="file-viewer">
      <div className="pf-vhead">
        <div className="pf-vtitle" title={absPath}>
          <Icon name={iconForKind(kind)} />
          <span className="pf-vname">{name}</span>
          <span className="pf-vmeta">{humanSize(info.size)} · {fmtDate(info.mtime)}</span>
          {flash && <span className="pf-flash" data-testid="reloaded">{flash}</span>}
        </div>
        <div className="pf-actions">
          {isText && (kind === 'code' || kind === 'text' || asSource || kind === 'csv' || kind === 'markdown' || kind === 'html') && (
            <button className={'pf-btn pf-btn-txt' + (wrap ? ' on' : '')} onClick={() => setWrap(w => !w)} title="Quebrar linhas longas">Quebra</button>
          )}
          {canSource && isText && (
            <div className="pf-seg" role="group" aria-label="Modo de exibição">
              <button className={!asSource ? 'on' : ''} onClick={() => setAsSource(false)}>
                {kind === 'markdown' ? 'Renderizado' : kind === 'csv' ? 'Tabela' : 'Pré-visualizar'}
              </button>
              <button className={asSource ? 'on' : ''} onClick={() => setAsSource(true)}>Fonte</button>
            </div>
          )}
          <button className="pf-btn" onClick={() => copy('path', absPath)} title="Copiar caminho" aria-label="Copiar caminho" data-testid="act-copy-path">
            <Icon name={copied === 'path' ? 'check' : 'link'} />
          </button>
          {isText && (
            <button className="pf-btn" onClick={() => copy('content', text)} title="Copiar conteúdo" aria-label="Copiar conteúdo" data-testid="act-copy-content">
              <Icon name={copied === 'content' ? 'check' : 'copy'} />
            </button>
          )}
          <a className="pf-btn" href={dl} download={name} title="Baixar" aria-label="Baixar" data-testid="act-download"><Icon name="download" /></a>
          {info.desktop && (
            <button className="pf-btn" onClick={() => desktop('vscode')} title="Abrir no VS Code" aria-label="Abrir no VS Code" data-testid="act-vscode"><Icon name="code" /></button>
          )}
          <button className="pf-btn" onClick={() => onMention?.(rel)} title="Mencionar no chat" aria-label="Mencionar no chat" data-testid="act-mention"><Icon name="chat" /></button>
        </div>
      </div>
      {isText && next != null && (
        <div className="pf-partial" data-testid="partial-bar">
          <span>Arquivo grande: {loadedPct}% carregado ({humanSize(next)} de {humanSize(info.size)}).</span>
          <button className="pf-btn pf-btn-txt" disabled={loadingText} onClick={() => loadText(next, info.chunk, true)}>{loadingText ? 'Carregando…' : 'Carregar mais'}</button>
        </div>
      )}
      <div className="pf-vbody">{body}</div>
    </div>
  )
}

function OtherCard({ info, dl, desktop, reason }) {
  return (
    <div className="pf-empty" data-testid="other-card">
      <Icon name={iconForKind(info.kind)} size="lg" />
      <div className="pf-empty-title">{info.name}</div>
      <div className="pf-empty-sub">{humanSize(info.size)} · {fmtDate(info.mtime)}</div>
      <div className="pf-empty-sub">{reason || 'Sem pré-visualização para este tipo de arquivo.'}</div>
      <div className="pf-empty-actions">
        <a className="pf-cta" href={dl} download={info.name}><Icon name="download" /> Baixar</a>
        {info.desktop && <button className="pf-cta alt" onClick={() => desktop('open')}><Icon name="external" /> Abrir no PC</button>}
      </div>
    </div>
  )
}
