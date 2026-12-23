// P10.1.6 — anexos do Brain: seleção/arrastar/colar, envio com progresso e cancelamento, chips, histórico e visualizador.
// O servidor guarda a cópia (DATA_DIR/orbita_brain/attachments); aqui nunca há caminho do computador. Anexos pendentes vivem no servidor
// (sobrevivem a recarga/troca de janela). Conteúdo de anexo é DADO: texto/Markdown sempre escapados (BrainMarkdown), SVG/HTML nunca renderizados.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { T } from '../../api'
import { oGet, oPost, copyText, fmtDate } from './obrainApi'
import BrainMarkdown from './BrainMarkdown'

export const ACCEPT = '.png,.jpg,.jpeg,.webp,.gif,.bmp,.heic,.heif,.pdf,.zip,.docx,.xlsx,.pptx,.md,.markdown,.txt,.csv,.tsv,.json,.html,.htm,.xml,.yaml,.yml,.log,.svg,.toml,.ini,.cfg,.sql,.py,.js,.ts,.tsx,.jsx,.java,.c,.h,.cpp,.cs,.go,.rs,.rb,.php,.sh,.bat,.ps1,.css,.kt,.swift'
export const LIMITS = { files: 8, totalMB: 60, fileMB: 25, imageMB: 20 }

export const PROC = {
  vision: ['ob-ok', 'Imagem para análise visual'],
  pdf: ['ob-ok', 'Disponível para análise (PDF)'],
  text: ['ob-ok', 'Texto extraído'],
  stored: ['ob-muted', 'Armazenado, não interpretável'],
  archive: ['ob-ok', 'Pacote ZIP'],
  failed: ['ob-err', 'Falha de processamento'],
}
export const fmtSize = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : n >= 1024 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${n} B`)
const fileUrl = (id, inline) => `/api/obrain/attachments/file?id=${encodeURIComponent(id)}${inline ? '&inline=1' : ''}&t=${encodeURIComponent(T)}`
const thumbUrl = (id) => `/api/obrain/attachments/thumb?id=${encodeURIComponent(id)}&t=${encodeURIComponent(T)}`
const isImg = (a) => a.kind === 'image' && ['png', 'jpg', 'jpeg', 'webp', 'gif'].includes(a.ext)
const ENTRY_LABEL = { analyzed: ['ob-ok', 'analisado'], stored: ['ob-muted', 'guardado'], ignored: ['ob-muted', 'ignorado'], blocked: ['ob-err', 'bloqueado'] }
export const zipSummary = (a) => {
  const z = a?.meta?.zip
  if (!z) return ''
  return `${z.files} arquivo${z.files === 1 ? '' : 's'} · ${z.analyzed} analisáve${z.analyzed === 1 ? 'l' : 'is'}${z.stored ? ` · ${z.stored} só guardado${z.stored === 1 ? '' : 's'}` : ''}${z.ignored ? ` · ${z.ignored} ignorado${z.ignored === 1 ? '' : 's'}` : ''}${z.blocked ? ` · ${z.blocked} bloqueado${z.blocked === 1 ? '' : 's'}` : ''}`
}
const uid = () => Math.random().toString(36).slice(2, 10)

/** Envio por XHR (progresso + cancelamento). Resolve { ok, attachment | error, code }. */
function uploadXhr(conv, file, onProgress, holder, uploadId) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest()
    holder.xhr = xhr
    xhr.open('POST', `/api/obrain/attachments/upload?conv=${encodeURIComponent(conv)}&name=${encodeURIComponent(file.name || 'colado')}&uid=${encodeURIComponent(uploadId)}&t=${encodeURIComponent(T)}`)
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    if (file.type) xhr.setRequestHeader('X-File-Type', file.type)
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100)) }
    xhr.onload = () => {
      let d = {}
      try { d = JSON.parse(xhr.responseText) } catch { /* resposta não-JSON */ }
      resolve(xhr.status === 200 && d.ok ? { ok: true, attachment: d.attachment } : { ok: false, error: d.error || `Falha no envio (HTTP ${xhr.status}).`, code: d.code })
    }
    xhr.onerror = () => resolve({ ok: false, error: 'Conexão interrompida durante o envio. Tente de novo.', code: 'network' })
    xhr.ontimeout = () => resolve({ ok: false, error: 'O envio demorou demais.', code: 'timeout' })
    xhr.onabort = () => resolve({ ok: false, cancelled: true, error: 'Envio cancelado.', code: 'cancelled' })
    xhr.timeout = 10 * 60 * 1000
    xhr.send(file)
  })
}

/** Estado dos anexos do rascunho de UMA conversa: enviados ao servidor (pendentes), em envio e reaproveitados de mensagens antigas. */
export function useAttachmentDraft(convId) {
  const [items, setItems] = useState([])       // { key, state:'uploading'|'ready'|'error', att?, name, size, progress, error, preview, holder }
  const [reuse, setReuse] = useState([])       // anexos antigos (objetos públicos)
  const [err, setErr] = useState('')
  const convRef = useRef(null)
  convRef.current = convId

  const refresh = useCallback(async () => {
    if (!convId) return
    const r = await oGet('attachments/pending', { conv: convId })
    if (!r.ok || convRef.current !== convId) return
    setItems(cur => {
      const inflight = cur.filter(x => x.state !== 'ready')
      const known = new Set(cur.filter(x => x.att).map(x => x.att.id))
      const fromServer = (r.attachments || []).map(a => {
        const old = cur.find(x => x.att?.id === a.id)
        return old ? { ...old, att: a } : { key: a.id, state: 'ready', att: a, name: a.name, size: a.size, preview: '' }
      })
      void known
      return [...fromServer, ...inflight]
    })
  }, [convId])
  useEffect(() => { setItems([]); setReuse([]); setErr(''); refresh() }, [convId, refresh])

  const add = useCallback(async (fileList) => {
    const files = Array.from(fileList || [])
    if (!files.length || !convId) return
    setErr('')
    let count = items.length + reuse.length
    for (const file of files) {
      if (count >= LIMITS.files) { setErr(`No máximo ${LIMITS.files} anexos por mensagem.`); break }
      count++
      const key = uid()
      const holder = { uid: uid() + uid() }      // id do envio: permite cancelar de verdade no servidor mesmo se a conexão não fechar na hora
      const preview = file.type?.startsWith('image/') && /^image\/(png|jpe?g|webp|gif)$/.test(file.type) ? URL.createObjectURL(file) : ''
      const name = file.name || `colado-${Date.now()}.png`
      setItems(c => [...c, { key, state: 'uploading', name, size: file.size, progress: 0, preview, holder }])
      uploadXhr(convId, file.name ? file : new File([file], name, { type: file.type }), (p) => setItems(c => c.map(x => (x.key === key ? { ...x, progress: p } : x))), holder, holder.uid).then(res => {
        if (res.cancelled) { setItems(c => c.filter(x => x.key !== key)); if (preview) URL.revokeObjectURL(preview); return }
        if (convRef.current !== convId) return
        setItems(c => {
          const out = c.map(x => (x.key === key ? (res.ok ? { ...x, state: 'ready', att: res.attachment, progress: 100, holder: null } : { ...x, state: 'error', error: res.error, holder: null }) : x))
          // uma releitura do servidor pode ter listado o mesmo anexo antes da resposta do envio chegar: nunca duplicar o chip
          return res.ok ? out.filter(x => x.key === key || x.att?.id !== res.attachment.id) : out
        })
      })
    }
  }, [convId, items.length, reuse.length])

  const remove = useCallback(async (item) => {
    if (item.state === 'uploading') { item.holder?.xhr?.abort(); if (item.holder?.uid) oPost('attachments/cancel', { conv_id: convId, upload_id: item.holder.uid }); return }
    if (item.state === 'error') { setItems(c => c.filter(x => x.key !== item.key)); return }
    const r = await oPost('attachments/delete', { conv_id: convId, id: item.att.id })
    if (r.ok) { setItems(c => c.filter(x => x.key !== item.key)); if (item.preview) URL.revokeObjectURL(item.preview) } else setErr(r.error || 'Não foi possível remover.')
  }, [convId])

  const ids = [...new Set(items.filter(x => x.state === 'ready').map(x => x.att.id))]
  const uploading = items.some(x => x.state === 'uploading')
  const clear = useCallback(() => { setItems([]); setReuse([]) }, [])
  const addReuse = useCallback((a) => setReuse(c => (c.some(x => x.id === a.id) || c.length + items.length >= LIMITS.files ? c : [...c, a])), [items.length])
  const removeReuse = useCallback((id) => setReuse(c => c.filter(x => x.id !== id)), [])
  return { items, reuse, ids, reuseIds: reuse.map(x => x.id), uploading, err, setErr, add, remove, clear, refresh, addReuse, removeReuse, count: items.length + reuse.length }
}

function Badge({ proc }) { const [cls, label] = PROC[proc] || PROC.stored; return <span className={`ob-badge ${cls}`} data-testid="ob-att-badge">{label}</span> }

/** Conteúdo de um pacote ZIP: árvore plana com estado e motivo; arquivo aceito abre no visualizador (é um anexo filho). */
export function ZipContents({ att, onOpenEntry }) {
  const [data, setData] = useState(null)
  const [open, setOpen] = useState({})
  useEffect(() => { let dead = false; oGet('attachments/zip', { id: att.id }).then(r => { if (!dead) setData(r.ok ? r : { error: r.error || 'Não foi possível ler o pacote.' }) }); return () => { dead = true } }, [att.id])
  if (!data) return <div className="st-row-desc">Carregando conteúdo do pacote…</div>
  if (data.error) return <div className="st-msg err" role="alert">{data.error}</div>
  const groups = {}
  for (const e of data.entries) { const dir = e.path.includes('/') ? e.path.slice(0, e.path.lastIndexOf('/')) : '(raiz)'; (groups[dir] ||= []).push(e) }
  const dirs = Object.keys(groups).sort()
  return (
    <div className="ob-zip" data-testid="ob-zip-contents">
      <div className="st-row-desc" data-testid="ob-zip-summary">{zipSummary(att)}</div>
      {dirs.map(d => (
        <details key={d} open={open[d] ?? dirs.length <= 6} onToggle={e => { const v = e.currentTarget.open; setOpen(o => (o[d] === v ? o : { ...o, [d]: v })) }}>
          <summary><b>{d}</b> <span className="st-row-desc">({groups[d].length})</span></summary>
          <ul className="ob-ziplist">
            {groups[d].map(e => {
              const [cls, label] = ENTRY_LABEL[e.status] || ENTRY_LABEL.ignored
              const base = e.path.slice(e.path.lastIndexOf('/') + 1)
              return (
                <li key={e.path} data-testid="ob-zip-entry" data-status={e.status}>
                  {e.id ? <button type="button" className="ob-link" onClick={() => onOpenEntry?.(e.id)} title={e.path}>{base}</button> : <span title={e.path}>{base}</span>}
                  {' '}<span className={`ob-badge ${cls}`}>{label}</span> <span className="st-row-desc">{fmtSize(e.size)}</span>
                  {e.reason && <span className="st-row-desc" data-testid="ob-zip-reason"> — {e.reason}</span>}
                  {e.injection_suspect && <span className="st-row-desc"> ⚠ contém trechos que parecem instruções ao modelo (tratados só como dado)</span>}
                </li>
              )
            })}
          </ul>
        </details>
      ))}
    </div>
  )
}

/** Chips dos anexos do rascunho (com pré-visualização, estado, progresso, remoção/cancelamento). */
export function DraftChips({ draft, onOpen }) {
  if (!draft.items.length && !draft.reuse.length) return null
  return (
    <div className="ob-attlist" data-testid="ob-attlist">
      {draft.items.map(x => (
        <div key={x.key} className={`ob-attchip${x.state === 'error' ? ' ob-atterr' : ''}`} data-testid="ob-attchip" data-state={x.state}>
          {(x.preview || (x.att && isImg(x.att))) ? <img className="ob-attthumb" alt="" src={x.preview || thumbUrl(x.att.id)} /> : <span className="ob-attthumb ob-attico"><Icon name="file" size={18} /></span>}
          <div className="ob-attinfo">
            <button type="button" className="ob-link ob-attname" title={x.name} disabled={!x.att} onClick={() => x.att && onOpen?.(x.att)}>{x.name}</button>
            <span className="st-row-desc">{(x.att?.ext || x.name.split('.').pop() || '').toUpperCase()} · {fmtSize(x.size)}{x.att?.kind === 'archive' ? ` · ${zipSummary(x.att)}` : ''}</span>
            {x.state === 'uploading' && x.progress >= 100 && /\.zip$/i.test(x.name) && <span className="st-row-desc" data-testid="ob-zip-processing">Validando e extraindo o pacote… (você pode cancelar)</span>}
            {x.state === 'uploading' && <div className="ob-prog" role="progressbar" aria-valuenow={x.progress} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${x.progress}%` }} /><span>{x.progress}%</span></div>}
            {x.state === 'ready' && <Badge proc={x.att.proc} />}
            {x.state === 'ready' && x.att.error && <span className="st-row-desc" data-testid="ob-att-note">{x.att.error}</span>}
            {x.state === 'ready' && x.att.kind === 'archive' && <button type="button" className="ob-link" onClick={() => onOpen?.(x.att)} data-testid="ob-zip-expand">Ver conteúdo do pacote</button>}
            {x.state === 'error' && <span className="st-msg err" role="alert" data-testid="ob-att-error">{x.error}</span>}
          </div>
          <button type="button" className="ob-link" onClick={() => draft.remove(x)} aria-label={x.state === 'uploading' ? 'Cancelar envio' : 'Remover anexo'} data-testid="ob-att-remove"><Icon name="x" size={14} /></button>
        </div>
      ))}
      {draft.reuse.map(a => (
        <div key={a.id} className="ob-attchip ob-attreuse" data-testid="ob-attchip" data-state="reuse">
          <span className="ob-attthumb ob-attico"><Icon name="refresh" size={16} /></span>
          <div className="ob-attinfo"><span className="ob-attname">{a.name}</span><span className="st-row-desc">anexo anterior · {fmtSize(a.size)}</span><Badge proc={a.proc} /></div>
          <button type="button" className="ob-link" onClick={() => draft.removeReuse(a.id)} aria-label="Remover anexo reaproveitado"><Icon name="x" size={14} /></button>
        </div>
      ))}
    </div>
  )
}

/** P10.1.11.1: botão "+" do composer. Abre um menu com Anexar arquivos / Foto (câmera) / Anexos anteriores; entradas de arquivo escondidas. */
export function AttachButtons({ draft, disabled, onPickPrevious, onTranscribe, onVoiceSettings, children }) {
  const fileRef = useRef(null)
  const camRef = useRef(null)
  const boxRef = useRef(null)
  const [open, setOpen] = useState(false)
  const canCam = typeof navigator !== 'undefined' && /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent || '')
  const onFiles = (e) => { draft.add(e.target.files); e.target.value = '' }
  useEffect(() => {
    if (!open) return undefined
    const down = (e) => { if (boxRef.current && !boxRef.current.contains(e.target)) setOpen(false) }
    const key = (e) => { if (e.key === 'Escape') { setOpen(false); boxRef.current?.querySelector('[data-testid=ob-plus]')?.focus() } }
    document.addEventListener('pointerdown', down); document.addEventListener('keydown', key)
    return () => { document.removeEventListener('pointerdown', down); document.removeEventListener('keydown', key) }
  }, [open])
  useEffect(() => { if (disabled) setOpen(false) }, [disabled])
  const pick = (fn) => () => { setOpen(false); fn() }
  return (
    <div className="ob-plusbox" ref={boxRef}>
      <input ref={fileRef} type="file" multiple accept={ACCEPT} hidden onChange={onFiles} data-testid="ob-file-input" />
      <input ref={camRef} type="file" accept="image/*" capture="environment" hidden onChange={onFiles} data-testid="ob-cam-input" />
      <button type="button" className="ob-plus" disabled={disabled} aria-haspopup="menu" aria-expanded={open} aria-label="Adicionar anexo" title="Adicionar (arquivos, foto, anexos anteriores)" onClick={() => setOpen(o => !o)} data-testid="ob-plus"><Icon name="plus" size={20} /></button>
      {open && (
        <div className="ob-plusmenu" role="menu" aria-label="Adicionar" data-testid="ob-plusmenu">
          <button type="button" role="menuitem" autoFocus onClick={pick(() => fileRef.current?.click())} title="Anexar arquivos (ou arraste/cole imagens)" data-testid="ob-attach"><Icon name="file" /> Anexar arquivos</button>
          {canCam && <button type="button" role="menuitem" onClick={pick(() => camRef.current?.click())} data-testid="ob-camera"><Icon name="image" /> Foto / câmera</button>}
          <button type="button" role="menuitem" onClick={pick(onPickPrevious)} title="Reutilizar um anexo já enviado a este projeto" data-testid="ob-reuse-btn"><Icon name="refresh" /> Anexos anteriores</button>
          {onTranscribe && <button type="button" role="menuitem" onClick={pick(onTranscribe)} title="Transcrever um arquivo de áudio (MP3, OGG, WAV, M4A, WebM, FLAC); o texto vai para o rascunho" data-testid="ob-transcribe"><Icon name="mic" /> Transcrever áudio</button>}
          {onVoiceSettings && <button type="button" role="menuitem" onClick={pick(onVoiceSettings)} data-testid="ob-voice-settings-btn"><Icon name="settings" /> Ajustes de transcrição</button>}
          {children}
        </div>
      )}
    </div>
  )
}

/** Seletor de anexos anteriores do projeto (busca por nome/conteúdo extraído). */
export function PreviousPicker({ project, onPick, onClose }) {
  const [q, setQ] = useState('')
  const [list, setList] = useState(null)
  useEffect(() => { let dead = false; const t = setTimeout(async () => { const r = await oGet('attachments', { project, q }); if (!dead) setList(r.ok ? r.attachments : []) }, 200); return () => { dead = true; clearTimeout(t) } }, [project, q])
  return (
    <div className="ob-modal" role="dialog" aria-modal="true" aria-label="Anexos anteriores" data-testid="ob-prev-picker" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="ob-modalbox">
        <div className="ob-actions"><b>Anexos anteriores deste projeto</b><span className="ob-grow" /><button className="ob-link" onClick={onClose} aria-label="Fechar"><Icon name="x" /></button></div>
        <input className="txt" autoFocus placeholder="Buscar por nome ou conteúdo…" value={q} onChange={e => setQ(e.target.value)} data-testid="ob-prev-search" />
        <div className="ob-prevlist">
          {list === null && <div className="st-row-desc">Carregando…</div>}
          {list && list.length === 0 && <div className="st-row-desc">Nenhum anexo encontrado.</div>}
          {(list || []).map(a => (
            <button key={a.id} type="button" className="ob-prevrow" onClick={() => { onPick(a); onClose() }} data-testid="ob-prev-row">
              <b>{a.name}</b> <span className="st-row-desc">{fmtSize(a.size)}{a.kind === 'archive' ? ` · ${zipSummary(a)}` : ''} · {fmtDate(a.created_at)}</span> <Badge proc={a.proc} />
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}

/** Anexos dentro de uma mensagem do histórico. */
export function MessageAttachments({ items, onOpen }) {
  if (!items?.length) return null
  return (
    <div className="ob-msgatts" data-testid="ob-msgatts">
      {items.map(a => (
        <button key={a.id} type="button" className="ob-attchip ob-attbtn" onClick={() => onOpen(a)} title={a.name} data-testid="ob-msgatt">
          {isImg(a) ? <img className="ob-attthumb" alt="" loading="lazy" src={thumbUrl(a.id)} /> : <span className="ob-attthumb ob-attico"><Icon name="file" size={18} /></span>}
          <span className="ob-attinfo"><span className="ob-attname">{a.name}</span><span className="st-row-desc">{fmtSize(a.size)}{a.kind === 'archive' ? ` · ${zipSummary(a)}` : ''}</span><Badge proc={a.proc} /></span>
        </button>
      ))}
    </div>
  )
}

const ACTIONS = [
  ['analyze', 'Analisar documento'], ['extract', 'Extrair conhecimento'], ['context', 'Registrar no contexto do projeto'],
  ['memory', 'Criar proposta de memória'], ['decision', 'Criar proposta de decisão'], ['pending', 'Registrar pendências'],
]

/** Visualizador: imagem (zoom), Markdown, texto, PDF (abre/baixa), informações, download, copiar texto extraído, ações explícitas. */
export function AttachmentViewer({ att, onClose, onSuggest, onReuse }) {
  const [text, setText] = useState(null)
  const [zoom, setZoom] = useState(0)          // 0 = ajustar; >0 = escala
  const [msg, setMsg] = useState('')
  const [info, setInfo] = useState(att)
  const [sub, setSub] = useState(null)        // arquivo interno de um ZIP aberto por cima
  const isZip = att.kind === 'archive'
  const subRef = useRef(null)
  subRef.current = sub
  const showText = att.has_text || ['md', 'markdown'].includes(att.ext)
  useEffect(() => { setInfo(att); setText(null); setZoom(0); setMsg(''); setSub(null); if (att.has_text) oGet('attachments/text', { id: att.id }).then(r => setText(r.ok ? r : { text: '', error: r.error })) }, [att])
  useEffect(() => { const k = (e) => e.key === 'Escape' && !subRef.current && onClose(); window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  const act = async (action, extra = {}) => {
    const r = await oPost('attachments/action', { id: att.id, action, ...extra })
    if (!r.ok) { setMsg(r.error || 'Falhou.'); return }
    if (r.suggested_text) { onSuggest?.(r.suggested_text, att); onClose(); return }
    if (r.written) { setMsg(`Pacote: ${r.written.length} registro(s) gravado(s), ${r.existing.length} já existia(m), ${r.skipped.length} pulado(s)${r.skipped.length ? ` (${r.skipped.map(x => `${x.path}: ${x.reason}`).join('; ')})` : ''}. Nada foi publicado.`); return }
    setMsg(`Gravado em ${r.rel}${r.existing ? ' (já existia)' : ''}. ${r.note || ''}`)
    const f = await oGet('attachments/info', { id: att.id }); if (f.ok) setInfo(f.attachment)
  }
  const openEntry = async (id) => { const f = await oGet('attachments/info', { id }); if (f.ok) setSub(f.attachment); else setMsg(f.error || 'Não foi possível abrir o arquivo.') }
  const [cls, label] = PROC[info.proc] || PROC.stored
  const md = ['md', 'markdown'].includes(att.ext)
  return (
    <div className="ob-modal" role="dialog" aria-modal="true" aria-label={`Anexo ${att.name}`} data-testid="ob-att-viewer" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="ob-modalbox ob-viewer">
        <div className="ob-actions"><b className="ob-attname">{att.name}</b><span className={`ob-badge ${cls}`}>{label}</span><span className="ob-grow" /><button className="ob-link" onClick={onClose} aria-label="Fechar" data-testid="ob-att-close"><Icon name="x" /></button></div>
        <div className="ob-viewbody">
          {isZip && <ZipContents att={att} onOpenEntry={openEntry} />}
          {isImg(att) && <div className="ob-imgwrap"><img alt={att.name} src={fileUrl(att.id, true)} style={zoom ? { width: `${zoom * 100}%`, maxWidth: 'none' } : { maxWidth: '100%', maxHeight: '60vh' }} data-testid="ob-att-img" /></div>}
          {isImg(att) && <div className="ob-actions"><button className="confirm-btn" onClick={() => setZoom(z => Math.max(0.25, (z || 1) - 0.25))} aria-label="Reduzir">−</button><button className="confirm-btn" onClick={() => setZoom(0)}>Ajustar</button><button className="confirm-btn" onClick={() => setZoom(1)}>100%</button><button className="confirm-btn" onClick={() => setZoom(z => Math.min(6, (z || 1) + 0.25))} aria-label="Ampliar" data-testid="ob-att-zoomin">+</button></div>}
          {showText && !isZip && text && (md ? <BrainMarkdown text={text.text} /> : <pre className="ob-pre" data-testid="ob-att-text">{text.text}</pre>)}
          {showText && text && text.truncated && <div className="st-row-desc">Texto exibido truncado.</div>}
          {att.ext === 'pdf' && <div className="st-row-desc">PDF: o modelo recebe o documento original (texto e páginas). <a href={fileUrl(att.id, true)} target="_blank" rel="noopener noreferrer">Abrir em nova aba</a></div>}
          {!isZip && !isImg(att) && !showText && att.ext !== 'pdf' && <div className="st-row-desc">Sem pré-visualização. {info.error}</div>}
        </div>
        <dl className="ob-attmeta" data-testid="ob-att-info">
          <dt>Tipo</dt><dd>{att.mime} (.{att.ext})</dd><dt>Tamanho</dt><dd>{fmtSize(att.size)}</dd>{att.zip_path && <><dt>Dentro do ZIP</dt><dd><code>{att.zip_path}</code></dd></>}
          <dt>Enviado</dt><dd>{fmtDate(att.created_at)}</dd><dt>SHA-256</dt><dd><code>{att.sha256}</code></dd>
          {att.meta?.width && <><dt>Dimensões</dt><dd>{att.meta.width}×{att.meta.height}</dd></>}
          {att.has_text && <><dt>Texto extraído</dt><dd>{att.text_chars} caracteres{att.text_truncated ? ' (truncado)' : ''}</dd></>}
          <dt>Compartilhamento</dt><dd>{info.share === 'shared' ? `copiado para a base: ${info.shared_rel}` : 'privado (só neste computador)'}</dd>
          {info.error && <><dt>Observação</dt><dd>{info.error}</dd></>}
        </dl>
        <div className="ob-actions">
          <a className="confirm-btn" href={fileUrl(att.id, false)} download={att.name} data-testid="ob-att-download"><Icon name="download" /> Baixar original</a>
          {att.has_text && text?.text && <button className="confirm-btn" onClick={async () => setMsg((await copyText(text.text)) ? 'Texto copiado.' : 'Não foi possível copiar.')}><Icon name="copy" /> Copiar texto extraído</button>}
          {att.status === 'sent' && <button className="confirm-btn" onClick={() => { onReuse?.(att); onClose() }} data-testid="ob-att-reuse"><Icon name="refresh" /> Usar em nova mensagem</button>}
        </div>
        {(att.status === 'sent' || att.status === 'child') && (
          <details className="ob-attactions"><summary>Ações com este {isZip ? 'pacote' : 'documento'}</summary>
            <div className="ob-actions">
              {isZip
                ? <>
                  <button className="confirm-btn" onClick={() => act('zip_import')} data-testid="ob-act-zip_import">Propor incorporação à base</button>
                  <button className="confirm-btn" onClick={() => window.confirm('Gravar na base de conhecimento um registro de fonte (Markdown, status "não revisado") para cada documento de texto deste pacote? Nada é sobrescrito e nada é publicado no GitHub sem seu commit e push.') && act('save_zip_kb', { confirm: true })} data-testid="ob-act-save_zip_kb">Incorporar documentos do pacote à base</button>
                </>
                : <>
                  {ACTIONS.map(([k, l]) => <button key={k} className="confirm-btn" onClick={() => act(k)} data-testid={`ob-act-${k}`}>{l}</button>)}
                  <button className="confirm-btn" onClick={() => window.confirm('Gravar um registro de fonte (Markdown) na base de conhecimento? Nada é publicado no GitHub sem seu commit e push.') && act('save_kb', { confirm: true })} data-testid="ob-act-save_kb">Salvar na base de conhecimento</button>
                </>}
              <button className="confirm-btn" onClick={() => window.confirm('Copiar o ARQUIVO ORIGINAL para a pasta attachments/ da base de conhecimento? Só use com documentos que você pode compartilhar.') && act('share', { confirm: true, confirm_share: true })} data-testid="ob-act-share">Compartilhar original na base</button>
            </div>
          </details>)}
        {msg && <div className="st-row-desc" role="status" data-testid="ob-att-msg">{msg}</div>}
      </div>
      {sub && <AttachmentViewer att={sub} onClose={() => setSub(null)} onSuggest={onSuggest} />}
    </div>
  )
}
