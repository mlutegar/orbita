import React, { useState, useRef, useEffect, forwardRef, memo, lazy, Suspense } from 'react'
import { createPortal } from 'react-dom'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useApp, MSG_TYPE } from '../../context/AppContext'
import { T, apiFetch, api } from '../../api'
import { BrainSendButton } from '../obrain/BrainSend'
import { openBrainSend } from '../obrain/brainSendStore'
import { copyToClipboard } from '../../utils/clipboard'
import { Sparkles, Copy, Check, FileText, Paperclip, User } from 'lucide-react'
import Icon, { IconText } from '../Icon'
import { prettyModelId } from '../../utils/model'
import GeneratedFiles from './GeneratedFiles'
import TtsButton from '../TtsButton'
import PathCode, { PathLink } from './PathCode'
import useOpenInFiles from '../files/useOpenInFiles'

function formatTs(ts) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  const now = new Date()
  const diffMin = Math.floor((now - d) / 60000)
  const diffH = Math.floor(diffMin / 60)
  const diffD = Math.floor(diffH / 24)
  if (diffMin < 1) return 'agora'
  if (diffMin < 60) return `há ${diffMin} min`
  if (diffH < 24) return `há ${diffH}h`
  if (diffD < 7) return `há ${diffD}d`
  return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })
}

// Carregado sob demanda: a lib de syntax highlighting é o maior peso do bundle.
const Highlighter = lazy(() => import('./Highlighter'))

// ── Bloco de código com syntax highlighting e botão de cópia ────────────────
function CodeBlock({ lang, code }) {
  const { state, dispatch } = useApp()
  const [copied, setCopied] = useState(false)
  const isDark = state.theme === 'dark'

  async function copyCode() {
    const ok = await copyToClipboard(code)
    setCopied(ok)
    setTimeout(() => setCopied(false), 1500)
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? 'Código copiado' : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
  }

  return (
    <div className="md-codeblock">
      <div className="md-codeblock-header">
        {lang && <span className="md-codeblock-lang">{lang}</span>}
        <button
          className={'md-codeblock-copy' + (copied ? ' ok' : '')}
          onClick={copyCode}
          title="Copiar código"
        >
          {copied ? <Icon name="check" /> : <Icon name="copy" />}
        </button>
      </div>
      {lang ? (
        <Suspense fallback={<pre style={{ padding: '10px 12px', margin: 0 }}><code>{code}</code></pre>}>
          <Highlighter
            dark={isDark}
            language={lang}
            PreTag="div"
            customStyle={{ margin: 0, padding: '10px 12px', borderRadius: '0 0 6px 6px', fontSize: '13px' }}
            codeTagProps={{ style: { fontFamily: 'monospace' } }}
          >
            {code}
          </Highlighter>
        </Suspense>
      ) : (
        <pre style={{ padding: '10px 12px', margin: 0 }}><code>{code}</code></pre>
      )}
    </div>
  )
}

// ── Componentes customizados para o markdown do Claude ──────────────────────
// Factory: precisa do tabKey para resolver src de imagens relativas ao projeto.
export function makeMdComponents(tabKey) {
  return {
    // react-markdown v10 removeu o prop `inline`. Código inline chega como <code>
    // (sem <pre> ao redor); blocos cercados chegam como <pre><code>. Por isso
    // separamos: `code` = sempre inline; `pre` = bloco (CodeBlock).
    code({ node, className, children, ...props }) {
      return <PathCode text={String(children).replace(/\n$/, '')} tabKey={tabKey} codeProps={props} />
    },
    pre({ children }) {
      const codeEl = Array.isArray(children) ? children[0] : children
      const cls = codeEl?.props?.className || ''
      const lang = cls.replace('language-', '')
      const code = String(codeEl?.props?.children ?? '').replace(/\n$/, '')
      return <CodeBlock lang={lang} code={code} />
    },
    // Links abrem em nova aba
    a({ href, children }) {
      return <PathLink href={href} tabKey={tabKey}>{children}</PathLink>
    },
    // Parágrafos sem margin-bottom excessiva
    p({ children }) {
      return <p className="md-p">{children}</p>
    },
    // Imagens markdown ![](...): URLs http(s)/data usam direto; caminhos
    // relativos ao projeto são resolvidos pelo endpoint de download.
    img({ src, alt }) {
      if (!src) return null
      let resolved = src
      const isAbsolute = /^([A-Za-z]:[/\\]|\/)/.test(src) // Windows C:\... ou Unix /...
      if (/^(https?:|data:|blob:)/i.test(src)) {
        resolved = src
      } else if (isAbsolute) {
        resolved = `/api/download_path?path=${encodeURIComponent(src)}&t=${encodeURIComponent(T)}`
      } else if (tabKey) {
        resolved = `/api/download?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(src)}&t=${encodeURIComponent(T)}`
      }
      return <InlineImage src={resolved} alt={alt || ''} />
    },
  }
}

// ── Botões de ação para arquivos (download + preview) ────────────────────────
const IMAGE_EXT = /\.(png|jpg|jpeg|gif|webp|bmp|svg|heic|heif)$/i

// Gera uma versão reduzida (thumbnail) só para o endpoint de uploads, que sabe
// redimensionar (?w=). Para os demais endpoints usa a imagem como está.
function thumbUrl(src, w = 640) {
  if (typeof src === 'string' && src.includes('/api/upload_view')) {
    return src + (src.includes('?') ? '&' : '?') + 'w=' + w
  }
  return src
}

// Thumbnail de imagem inline reutilizável: clique → lightbox em tela cheia.
// - fallback: se a imagem não carregar (ex.: arquivo apagado), mostra chip com nome
// - skeleton/spinner: placeholder enquanto carrega
// - max-height: imagens altas não dominam o chat
// - galeria: se `images`/`index` forem passados, o lightbox navega entre todas
function InlineImage({ src, alt, images, index = 0 }) {
  const [lightboxOpen, setLightboxOpen] = useState(false)
  const [status, setStatus] = useState('loading') // 'loading' | 'ok' | 'error'
  const gallery = Array.isArray(images) && images.length ? images : [{ src, alt }]

  if (status === 'error') {
    return (
      <span
        className="flex items-center gap-1 text-xs px-1.5 py-0.5 rounded"
        style={{ background: 'var(--z700)', color: 'var(--z400)' }}
        title="Imagem indisponível (arquivo removido)"
      >
        <Paperclip size={10} />
        {alt || 'imagem'}
      </span>
    )
  }

  return (
    <>
      <div
        className="file-inline-img-wrap"
        style={status === 'loading'
          ? { minHeight: 80, minWidth: 120, borderRadius: 8, background: 'var(--z800)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }
          : undefined}
      >
        {status === 'loading' && <span className="inline-img-spinner" aria-hidden="true" />}
        <img
          src={thumbUrl(src)}
          alt={alt}
          loading="lazy"
          className="file-inline-img"
          style={{
            cursor: 'zoom-in', maxWidth: '100%', maxHeight: 320,
            borderRadius: 8, display: status === 'ok' ? 'block' : 'none',
            imageOrientation: 'from-image',
          }}
          onLoad={() => setStatus('ok')}
          onError={() => setStatus('error')}
          onClick={() => setLightboxOpen(true)}
        />
      </div>
      {lightboxOpen && <ImageLightbox images={gallery} startIndex={index} onClose={() => setLightboxOpen(false)} />}
    </>
  )
}

export function FileActions({ filePath, tabKey, toolName }) {
  const openInFiles = useOpenInFiles()
  const [imgExpanded, setImgExpanded] = useState(() => IMAGE_EXT.test((filePath || '').replace(/\\/g, '/').split('/').pop() || ''))
  const [lightboxOpen, setLightboxOpen] = useState(false)
  const [sharing, setSharing]         = useState(false)
  if (!filePath || !tabKey) return null
  const fileName = filePath.replace(/\\/g, '/').split('/').pop()
  const downloadUrl = `/api/download?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`
  const isEdit = toolName === 'Edit' || toolName === 'MultiEdit' || toolName === 'str_replace_editor'
  const isImage = IMAGE_EXT.test(fileName)
  const icon = isEdit ? 'edit' : isImage ? 'image' : 'file'

  function openVSCode() {
    apiFetch(`/api/open_vscode?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(filePath)}`)
  }

  // Força download via blob (evita o browser abrir o arquivo inline)
  async function forceDownload() {
    try {
      const res = await fetch(downloadUrl)
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = fileName
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      setTimeout(() => URL.revokeObjectURL(url), 5000)
    } catch {
      // fallback: link direto
      const a = document.createElement('a')
      a.href = downloadUrl
      a.download = fileName
      a.click()
    }
  }

  // Compartilha via Web Share API ou baixa com dica
  async function share() {
    setSharing(true)
    try {
      const res = await fetch(downloadUrl)
      const blob = await res.blob()
      const file = new File([blob], fileName, { type: blob.type || 'application/octet-stream' })
      if (navigator.share && navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ files: [file], title: fileName })
      } else if (navigator.share) {
        await navigator.share({ title: fileName, text: fileName })
      } else {
        // HTTP sem Web Share API: baixa e orienta
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url; a.download = fileName
        document.body.appendChild(a); a.click(); document.body.removeChild(a)
        setTimeout(() => URL.revokeObjectURL(url), 5000)
        alert('Arquivo baixado! Abra o app Arquivos/Downloads e compartilhe para o WhatsApp')
      }
    } catch (e) {
      if (e.name !== 'AbortError') console.error('share error', e)
    } finally {
      setSharing(false)
    }
  }

  return (
    <span className="file-actions">
      <span className="file-action-name"><Icon name={icon} /> {fileName}</span>
      {isImage && (
        <button
          className="file-action-btn preview-btn"
          onClick={() => setImgExpanded(e => !e)}
          title={imgExpanded ? 'Ocultar imagem' : 'Ver imagem'}
        >
          {imgExpanded ? <Icon name="chevron-up" /> : <Icon name="image" />}
        </button>
      )}
      <button
        className="file-action-btn preview-btn"
        onClick={() => openInFiles(tabKey, filePath, fileName)}
        title="Visualizar arquivo"
      >
        <Icon name="eye" />
      </button>
      <button
        className="file-action-btn download-btn"
        onClick={forceDownload}
        title="Baixar arquivo"
      >
        <Icon name="download" />
      </button>
      <button
        className="file-action-btn"
        onClick={share}
        disabled={sharing}
        title="Compartilhar (WhatsApp, Drive…)"
        style={{ opacity: sharing ? 0.5 : 1 }}
      >
        {sharing ? <Icon name="working" /> : <Icon name="external" />}
      </button>
      <button
        className="file-action-btn vscode-btn"
        onClick={openVSCode}
        title="Abrir no VS Code"
      >
        <Icon name="code" />
      </button>
      {isImage && imgExpanded && (
        <div className="file-inline-img-wrap">
          <img
            src={downloadUrl}
            alt={fileName}
            loading="lazy"
            className="file-inline-img"
            style={{ cursor: 'zoom-in' }}
            onClick={() => setLightboxOpen(true)}
          />
        </div>
      )}
      {lightboxOpen && <ImageLightbox images={[{ src: downloadUrl, alt: fileName }]} onClose={() => setLightboxOpen(false)} />}
    </span>
  )
}

// ── Baixa/compartilha uma imagem pela URL (Web Share API → WhatsApp/rolo) ─────
async function downloadOrShareImage(src, name) {
  const fileName = (name || 'imagem').replace(/[\\/]/g, '_')
  try {
    const res = await fetch(src)
    const blob = await res.blob()
    const file = new File([blob], fileName, { type: blob.type || 'image/*' })
    if (navigator.share && navigator.canShare && navigator.canShare({ files: [file] })) {
      await navigator.share({ files: [file], title: fileName })
      return
    }
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = fileName
    document.body.appendChild(a); a.click(); document.body.removeChild(a)
    setTimeout(() => URL.revokeObjectURL(url), 5000)
  } catch (e) {
    if (e.name !== 'AbortError') {
      const a = document.createElement('a')
      a.href = src; a.download = fileName; a.target = '_blank'
      a.click()
    }
  }
}

// ── Copia uma imagem (pela URL) para a área de transferência ──────────────────
async function copyImage(src, dispatch) {
  try {
    const res = await fetch(src)
    const blob = await res.blob()
    if (navigator.clipboard && window.ClipboardItem) {
      // Safari aceita só alguns tipos; tenta direto, cai para PNG via canvas
      try {
        await navigator.clipboard.write([new window.ClipboardItem({ [blob.type]: blob })])
        dispatch?.({ type: 'SET_FLASH', flash: { text: 'Imagem copiada', kind: 'ok' } })
        return
      } catch {
        const bmp = await createImageBitmap(blob)
        const canvas = document.createElement('canvas')
        canvas.width = bmp.width; canvas.height = bmp.height
        canvas.getContext('2d').drawImage(bmp, 0, 0)
        const png = await new Promise(r => canvas.toBlob(r, 'image/png'))
        await navigator.clipboard.write([new window.ClipboardItem({ 'image/png': png })])
        dispatch?.({ type: 'SET_FLASH', flash: { text: 'Imagem copiada', kind: 'ok' } })
        return
      }
    }
    throw new Error('sem clipboard')
  } catch {
    dispatch?.({ type: 'SET_FLASH', flash: { text: 'Não foi possível copiar a imagem', kind: 'err' } })
  }
}

// ── Lightbox: modal de imagem em tela cheia com gestos e galeria ──────────────
// Aceita `images` (array de {src, alt}) e navega com setas/teclado/swipe horizontal.
function ImageLightbox({ images, startIndex = 0, onClose }) {
  const { dispatch } = useApp()
  const list = Array.isArray(images) && images.length ? images : []
  const [idx, setIdx] = useState(Math.min(Math.max(0, startIndex), Math.max(0, list.length - 1)))
  // transform: escala + deslocamento (pan)
  const [t, setT] = useState({ scale: 1, x: 0, y: 0 })
  const [dragY, setDragY] = useState(0) // swipe-down para fechar (quando não ampliado)
  const gesture = useRef(null)          // estado do gesto de toque em andamento
  const lastTap = useRef(0)
  const imgRef = useRef(null)

  const current = list[idx] || {}
  const hasPrev = idx > 0
  const hasNext = idx < list.length - 1
  const resetTransform = () => setT({ scale: 1, x: 0, y: 0 })
  const goPrev = () => { if (hasPrev) { setIdx(i => i - 1); resetTransform() } }
  const goNext = () => { if (hasNext) { setIdx(i => i + 1); resetTransform() } }

  useEffect(() => {
    function onKey(e) {
      if (e.key === 'Escape') onClose()
      else if (e.key === 'ArrowLeft') goPrev()
      else if (e.key === 'ArrowRight') goNext()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [idx, hasPrev, hasNext])

  const dist = (ts) => Math.hypot(ts[0].clientX - ts[1].clientX, ts[0].clientY - ts[1].clientY)

  // Limita o pan às bordas da imagem ampliada (não deixa "fugir" da tela)
  function clampPan(x, y, scale) {
    const el = imgRef.current
    if (!el) return { x, y }
    const maxX = Math.max(0, (el.clientWidth * scale - el.clientWidth) / 2)
    const maxY = Math.max(0, (el.clientHeight * scale - el.clientHeight) / 2)
    return { x: Math.min(maxX, Math.max(-maxX, x)), y: Math.min(maxY, Math.max(-maxY, y)) }
  }

  function onTouchStart(e) {
    if (e.touches.length === 2) {
      gesture.current = { mode: 'pinch', startDist: dist(e.touches), startScale: t.scale, startT: { ...t } }
    } else if (e.touches.length === 1) {
      gesture.current = {
        mode: t.scale > 1 ? 'pan' : 'swipe',
        startX: e.touches[0].clientX, startY: e.touches[0].clientY, startT: { ...t },
      }
    }
  }
  function onTouchMove(e) {
    const g = gesture.current
    if (!g) return
    if (g.mode === 'pinch' && e.touches.length === 2) {
      const scale = Math.min(5, Math.max(1, g.startScale * (dist(e.touches) / g.startDist)))
      setT(prev => ({ ...prev, scale }))
    } else if (g.mode === 'pan' && e.touches.length === 1) {
      const dx = e.touches[0].clientX - g.startX
      const dy = e.touches[0].clientY - g.startY
      setT({ scale: g.startT.scale, ...clampPan(g.startT.x + dx, g.startT.y + dy, g.startT.scale) })
    } else if (g.mode === 'swipe' && e.touches.length === 1) {
      const dy = e.touches[0].clientY - g.startY
      const dx = e.touches[0].clientX - g.startX
      // horizontal domina → navegação; vertical pra baixo → fechar
      if (Math.abs(dx) > Math.abs(dy)) { g.horiz = dx } else if (dy > 0) setDragY(dy)
    }
  }
  function onTouchEnd() {
    const g = gesture.current
    if (g && g.mode === 'swipe') {
      if (g.horiz != null && Math.abs(g.horiz) > 60) {
        if (g.horiz < 0) goNext(); else goPrev()
      } else if (dragY > 110) { onClose(); gesture.current = null; return }
      setDragY(0)
    }
    if (g && g.mode === 'pinch' && t.scale <= 1.02) resetTransform()
    gesture.current = null
  }
  function onImgClick(e) {
    e.stopPropagation()
    const now = Date.now()
    if (now - lastTap.current < 300) {
      setT(prev => prev.scale > 1 ? { scale: 1, x: 0, y: 0 } : { scale: 2, x: 0, y: 0 })
    }
    lastTap.current = now
  }

  const opacity = Math.max(0.3, 1 - dragY / 400)
  const navBtn = (side) => ({
    position: 'absolute', top: '50%', [side]: 10, transform: 'translateY(-50%)',
    background: 'rgba(var(--ov), 0.15)', border: 'none', borderRadius: '50%',
    width: 44, height: 44, cursor: 'pointer', color: 'white', fontSize: 22, lineHeight: 1, zIndex: 2,
  })

  return (
    <div
      onClick={onClose}
      style={{
        position: 'fixed', inset: 0, background: `rgba(0,0,0,${0.92 * opacity})`, zIndex: 9999,
        display: 'flex', alignItems: 'center', justifyContent: 'center', touchAction: 'none',
        overflow: 'hidden',
      }}
    >
      <button
        onClick={(e) => { e.stopPropagation(); onClose() }}
        title="Fechar"
        style={{ position: 'absolute', top: 16, right: 16, background: 'rgba(var(--ov), 0.15)', border: 'none', borderRadius: '50%', width: 40, height: 40, cursor: 'pointer', color: 'white', fontSize: 18, lineHeight: 1, zIndex: 2 }}
      ><Icon name="x" /></button>
      <div style={{ position: 'absolute', top: 16, left: 16, display: 'flex', gap: 8, zIndex: 2 }}>
        <button
          onClick={(e) => { e.stopPropagation(); downloadOrShareImage(current.src, current.alt) }}
          title="Baixar / compartilhar"
          style={{ background: 'rgba(var(--ov), 0.15)', border: 'none', borderRadius: '50%', width: 40, height: 40, cursor: 'pointer', color: 'white', fontSize: 17, lineHeight: 1 }}
        ><Icon name="download" /></button>
        <button
          onClick={(e) => { e.stopPropagation(); copyImage(current.src, dispatch) }}
          title="Copiar imagem"
          style={{ background: 'rgba(var(--ov), 0.15)', border: 'none', borderRadius: '50%', width: 40, height: 40, cursor: 'pointer', color: 'white', fontSize: 15, lineHeight: 1 }}
        ><Icon name="copy" /></button>
      </div>
      {list.length > 1 && (
        <span style={{ position: 'absolute', bottom: 16, left: '50%', transform: 'translateX(-50%)', color: 'white', fontSize: 13, background: 'rgba(0,0,0,0.4)', padding: '2px 10px', borderRadius: 12, zIndex: 2 }}>
          {idx + 1} / {list.length}
        </span>
      )}
      {hasPrev && <button onClick={(e) => { e.stopPropagation(); goPrev() }} title="Anterior" style={navBtn('left')}>‹</button>}
      {hasNext && <button onClick={(e) => { e.stopPropagation(); goNext() }} title="Próxima" style={navBtn('right')}>›</button>}
      <img
        ref={imgRef}
        src={current.src}
        alt={current.alt}
        onClick={onImgClick}
        onTouchStart={onTouchStart}
        onTouchMove={onTouchMove}
        onTouchEnd={onTouchEnd}
        draggable={false}
        style={{
          maxWidth: '95vw', maxHeight: '90vh', objectFit: 'contain', borderRadius: 8,
          boxShadow: '0 8px 32px rgba(0,0,0,0.6)', imageOrientation: 'from-image',
          transform: `translate(${t.x}px, ${t.y + dragY}px) scale(${t.scale})`,
          transition: gesture.current ? 'none' : 'transform 0.18s ease-out',
          cursor: t.scale > 1 ? 'grab' : 'zoom-in',
        }}
      />
    </div>
  )
}

// ── Detecta caminhos de arquivo mencionados em texto livre ───────────────────
const KNOWN_EXT = 'pdf|docx|xlsx|xls|pptx|png|jpg|jpeg|gif|webp|svg|csv|zip|txt|md|html|mp4|webm|mp3|wav'
const FULL_PATH_RE = new RegExp(
  `((?:[\\w\\-\\.]+\\/)+[\\w\\-\\. ]+\\.(?:${KNOWN_EXT}))`,
  'gi'
)
const FILE_NAME_RE = new RegExp(
  `([\\w\\-\\. ]+\\.(?:${KNOWN_EXT}))\\s*$`
)
const DIR_CONTEXT_RE = /(?:em\s+)?((?:[\w-.]+\/)+)\s*:?\s*$/

function extractMentionedFiles(text) {
  if (!text) return []
  const seen = new Set()
  const results = []

  // Regex 1: caminhos completos com barra no texto (ex: docs/cronogramas/rel.pdf)
  let m
  FULL_PATH_RE.lastIndex = 0
  while ((m = FULL_PATH_RE.exec(text)) !== null) {
    const p = m[1].trim()
    if (!seen.has(p)) { seen.add(p); results.push(p) }
  }

  // Regex 2: contexto de diretório + nome de arquivo em linhas subsequentes
  const lines = text.split('\n')
  let dirContext = null
  for (const line of lines) {
    const dirMatch = line.match(DIR_CONTEXT_RE)
    if (dirMatch) { dirContext = dirMatch[1]; continue }
    const fileMatch = line.match(FILE_NAME_RE)
    if (fileMatch) {
      // P45: tira o marcador de lista ("- n3.png" virava a pasta + "- n3.png", e a miniatura quebrava)
      const name = fileMatch[1].trim().replace(/^(?:[-*•]|\d+[.)])\s+/, '')
      const fullPath = dirContext ? dirContext + name : name
      // só adiciona bare filename (sem slash) se tiver contexto de dir
      if (!seen.has(fullPath) && (fullPath.includes('/') || dirContext)) {
        seen.add(fullPath)
        results.push(fullPath)
      }
    }
  }

  return results
}

// ── Detecta caminhos absolutos (Windows/Unix) em texto livre ────────────────
// Remove blocos de código (``` ... ```) para não detectar exemplos como arquivos reais
function stripCodeBlocks(text) {
  // Remove blocos cercados (```...```) e código inline (`...`)
  return text
    .replace(/```[\s\S]*?```/g, '')
    .replace(/`[^`\n]+`/g, '')
}

// Windows: C:\foo\bar  ou  C:/foo/bar  (com ou sem extensão)
const WIN_PATH_RE = /[A-Za-z]:[/\\](?:[^\s"'<>\n]+[/\\])*[^\s"'<>\n]+/g
// Unix: qualquer caminho absoluto com ao menos um nível + extensão ou subpasta conhecida
const UNIX_PATH_RE = /\/(?:home|Users|var|etc|opt|tmp|srv|mnt|workspace|app|data|projects?|code|src)[^\s"'<>\n]*/g

// Extensões que confirmam que é um arquivo (não apenas um diretório)
const FILE_EXT_RE = /\.\w{1,6}$/

function extractAbsolutePaths(text) {
  if (!text) return []
  const stripped = stripCodeBlocks(text)
  const seen = new Set()
  const results = []
  function add(p) {
    const clean = p.replace(/[.,):;'"]+$/, '')  // remove pontuação final
    if (!clean || seen.has(clean)) return
    // Só inclui se parece ter extensão de arquivo ou barra final indicando pasta
    // (Windows paths sem extensão também são válidos — ex: C:\Users\mlute\relatorio)
    seen.add(clean)
    results.push(clean)
  }
  WIN_PATH_RE.lastIndex = 0
  let m
  while ((m = WIN_PATH_RE.exec(stripped)) !== null) add(m[0])
  UNIX_PATH_RE.lastIndex = 0
  while ((m = UNIX_PATH_RE.exec(stripped)) !== null) {
    // Unix: só inclui se tem extensão de arquivo (evita /home/user em branco)
    if (FILE_EXT_RE.test(m[0].replace(/[.,):;'"]+$/, ''))) add(m[0])
  }
  return results
}

// ── Botões de ação para caminhos absolutos detectados no chat ────────────────
function AbsPathDownloadBtn({ filePath, tabKey }) {
  const { dispatch } = useApp()
  const openInFiles = useOpenInFiles()
  const [openingVsc, setOpeningVsc] = useState(false)

  const fileName = filePath.replace(/\\/g, '/').split('/').pop()
  // Pasta pai do arquivo
  const parentDir = filePath.includes('\\')
    ? filePath.substring(0, filePath.lastIndexOf('\\'))
    : filePath.substring(0, filePath.lastIndexOf('/'))

  async function handleDownload(e) {
    e.stopPropagation()
    // Baixa direto via blob — sem precisar colar o caminho na tela manual.
    const url = `/api/download_path?path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`
    try {
      const res = await fetch(url)
      if (!res.ok) {
        let msg = `Erro ${res.status}`
        try { const d = await res.json(); msg = d.error || msg } catch {}
        throw new Error(msg)
      }
      const blob = await res.blob()
      const objUrl = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = objUrl
      a.download = fileName
      document.body.appendChild(a); a.click(); document.body.removeChild(a)
      setTimeout(() => URL.revokeObjectURL(objUrl), 5000)
      dispatch({ type: 'SET_FLASH', flash: { text: `${fileName} baixado`, kind: 'ok' } })
    } catch (err) {
      // Fallback: abre a tela manual já pré-preenchida
      dispatch({ type: 'SET_DOWNLOAD_PATH', path: filePath })
      dispatch({ type: 'SET_SCREEN', screen: 'file_download' })
      dispatch({ type: 'SET_FLASH', flash: { text: `${err.message}`, kind: 'err' } })
    }
  }

  function handlePreview(e) {
    e.stopPropagation()
    openInFiles(tabKey || '', filePath, fileName)
  }

  async function handleOpenFolder(e) {
    e.stopPropagation()
    setOpeningVsc(true)
    try {
      await apiFetch(`/api/open_vscode?path=${encodeURIComponent(parentDir)}`)
    } catch {}
    finally { setOpeningVsc(false) }
  }

  const isImage = IMAGE_EXT.test(fileName)

  return (
    <span
      className="abs-path-download"
      style={{ display: 'flex', alignItems: 'center', gap: 5, flexWrap: 'wrap', margin: '2px 0' }}
    >
      {isImage && (
        <div style={{ flexBasis: '100%' }}>
          <InlineImage
            src={`/api/download_path?path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`}
            alt={fileName}
          />
        </div>
      )}
      <code style={{ fontSize: 12, wordBreak: 'break-all', flex: 1, minWidth: 0 }}>{filePath}</code>
      <span style={{ display: 'flex', gap: 4, flexShrink: 0 }}>
        <button
          onClick={handlePreview}
          title="Visualizar arquivo"
          style={btnStyle('var(--muted, #888)')}
        ><Icon name="eye" /></button>
        <button
          onClick={handleDownload}
          title={`Baixar "${fileName}" no celular`}
          style={btnStyle('var(--blue, #3b82f6)')}
        ><Icon name="download" /> baixar</button>
        <button
          onClick={handleOpenFolder}
          title="Abrir pasta no VS Code"
          disabled={openingVsc}
          style={btnStyle('var(--muted, #555)', openingVsc)}
        ><Icon name="code" /></button>
      </span>
    </span>
  )
}

function btnStyle(bg, disabled = false) {
  return {
    background: bg, border: 'none', borderRadius: 6,
    color: '#fff', cursor: disabled ? 'default' : 'pointer',
    fontSize: 11, fontWeight: 600, padding: '2px 7px',
    whiteSpace: 'nowrap', opacity: disabled ? 0.5 : 1,
  }
}

// Botão para baixar todos os caminhos de uma mensagem como ZIP
function DownloadAllBtn({ paths }) {
  const { dispatch } = useApp()
  const [busy, setBusy] = useState(false)

  async function handleDownloadAll(e) {
    e.stopPropagation()
    setBusy(true)
    try {
      const qs = paths.map(p => `paths=${encodeURIComponent(p)}`).join('&')
      const res = await fetch(`/api/download_path_zip?${qs}&t=${T}`)
      if (!res.ok) {
        let msg = `Erro ${res.status}`
        try { const d = await res.json(); msg = d.error || msg } catch {}
        dispatch({ type: 'SET_FLASH', flash: { text: `${msg}`, kind: 'err' } })
        return
      }
      const blob = await res.blob()
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = 'arquivos.zip'
      document.body.appendChild(a); a.click(); document.body.removeChild(a)
      setTimeout(() => URL.revokeObjectURL(a.href), 5000)
      dispatch({ type: 'SET_FLASH', flash: { text: `arquivos.zip baixado`, kind: 'ok' } })
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `${e.message}`, kind: 'err' } })
    } finally {
      setBusy(false)
    }
  }

  return (
    <button
      onClick={handleDownloadAll}
      disabled={busy}
      title="Baixar todos como ZIP"
      style={{ ...btnStyle('var(--blue, #3b82f6)', busy), marginTop: 4, fontSize: 12, padding: '4px 10px' }}
    >
      {busy ? <><Icon name="working" />{" Compactando…"}</> : <><Icon name="package" />{" Baixar todos ("}{paths.length}{") como ZIP"}</>}
    </button>
  )
}

const Message = forwardRef(function Message({ item, tabKey, isGrouped, isStreaming, 'data-msg-index': dataMsgIndex }, ref) {
  const [copyState, setCopyState] = useState('idle')
  const [expanded, setExpanded] = useState(false)
  const [longPressMenu, setLongPressMenu] = useState(false)
  const longPressTimer = useRef(null)
  const touchStartY = useRef(null)
  const { state: appState, dispatch } = useApp()
  // P44: editar mensagem enviada no próprio lugar (fork da sessão) + versões "‹ 1/2 ›"
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const [sendingEdit, setSendingEdit] = useState(false)
  const editTab = tabKey ? appState.tabs[tabKey] : null
  const editGroup = (editTab?.edits || []).find(g => g.anchor === item.id) || null
  const canEdit = item.type === MSG_TYPE.USER && !!item.id && typeof item.seq === 'number' && !!editTab
    && (editTab.backend || 'claude') === 'claude'
  const editBlocked = !!editTab?.busy

  function startEdit() {
    if (editBlocked) {
      dispatch({ type: 'SET_FLASH', flash: { text: 'O Claude está trabalhando nesta aba. Espere terminar (ou interrompa) para editar a mensagem.', kind: 'err', duration: 3800 } })
      return
    }
    setDraft(item.text || '')
    setEditing(true)
  }

  async function submitEdit() {
    const t = draft.trim()
    if (!t || sendingEdit) return
    if (t === (item.text || '').trim()) { setEditing(false); return }
    setSendingEdit(true)
    try {
      const res = await api('/api/edit_message', { key: tabKey, id: item.id, text: t }, { noRetry: true, timeout: 45000 })
      const d = await res.json().catch(() => ({}))
      if (!res.ok || d.error) throw new Error(d.error || `Erro ${res.status}`)
      setEditing(false)
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: e.message || 'Falha ao editar', kind: 'err', duration: 5000 } })
    } finally {
      setSendingEdit(false)
    }
  }

  async function switchVersion(delta) {
    if (!editGroup) return
    const v = editGroup.active + delta
    if (v < 0 || v >= editGroup.total) return
    if (editBlocked) {
      dispatch({ type: 'SET_FLASH', flash: { text: 'Espere o Claude terminar para trocar de versão.', kind: 'err', duration: 3000 } })
      return
    }
    try {
      const res = await api('/api/edit_switch', { key: tabKey, gid: editGroup.gid, version: v }, { noRetry: true, timeout: 30000 })
      const d = await res.json().catch(() => ({}))
      if (!res.ok || d.error) throw new Error(d.error || `Erro ${res.status}`)
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: e.message || 'Falha ao trocar de versão', kind: 'err', duration: 4000 } })
    }
  }

  async function copyText() {
    const ok = await copyToClipboard(item.text)
    setCopyState(ok ? 'ok' : 'fail')
    setTimeout(() => setCopyState('idle'), 1500)
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? 'Mensagem copiada' : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
  }

  function editAndResend() {
    // Preenche o input apenas com o texto (sem os nomes de arquivo, que são exibidos separadamente)
    dispatch({ type: 'SET_PREFILL', text: item.text || '' })
  }

  // ── Long-press para menu de ações rápidas (#6) ───────────────────────────
  function onMsgTouchStart(e) {
    touchStartY.current = e.touches[0]?.clientY ?? null
    longPressTimer.current = setTimeout(() => {
      // Se o usuário já começou a selecionar texto nativamente, não interrompe
      const sel = window.getSelection()
      if (sel && sel.rangeCount > 0 && !sel.isCollapsed) return
      setLongPressMenu(true)
    }, 750) // 750ms dá tempo ao iOS iniciar seleção nativa antes do menu
  }
  function onMsgTouchEnd() {
    clearTimeout(longPressTimer.current)
    touchStartY.current = null
  }
  function onMsgTouchMove(e) {
    // Cancela apenas se arrastar >10px (evita cancelar por pequeno tremor ao segurar)
    const y = e.touches[0]?.clientY
    if (touchStartY.current !== null && y !== undefined) {
      if (Math.abs(y - touchStartY.current) > 10) {
        clearTimeout(longPressTimer.current)
        touchStartY.current = null
      }
    }
  }

  function LongPressMenu() {
    if (!longPressMenu) return null
    // P40: portal no body — o menu nunca fica atrás do painel de segundo plano, input ou barras fixas.
    return createPortal(
      <div className="lp-overlay" data-testid="lp-overlay" onClick={() => setLongPressMenu(false)}>
        <div className="lp-menu" onClick={e => e.stopPropagation()}>
          <button className="lp-item" onClick={async () => { await copyText(); setLongPressMenu(false) }}>
            <Icon name="copy" /> Copiar
          </button>
          {canEdit && item.text && (
            <button className="lp-item" onClick={() => { startEdit(); setLongPressMenu(false) }}>
              <Icon name="edit" /> Editar mensagem
            </button>
          )}
          {item.type === MSG_TYPE.ASSISTANT && item.id && tabKey && item.text && (
            <button className="lp-item" data-testid="lp-brainsend" onClick={() => { setLongPressMenu(false); openBrainSend({ tabKey, scope: 'message', msgId: item.id }) }}>
              <Icon name="send" /> Enviar ao Brain
            </button>
          )}
          {item.type !== MSG_TYPE.USER && item.text && (
            <button className="lp-item" onClick={() => { editAndResend(); setLongPressMenu(false) }}>
              <Icon name="undo" /> Usar como prompt
            </button>
          )}
          {item.text && (
            <button className="lp-item" onClick={() => {
              try {
                const favs = JSON.parse(localStorage.getItem('prompt_favorites') || '[]')
                const exists = favs.some(f => f.text === item.text)
                if (!exists) {
                  favs.unshift({ text: item.text, ts: Math.floor(Date.now() / 1000) })
                  localStorage.setItem('prompt_favorites', JSON.stringify(favs))
                  dispatch({ type: 'SET_FLASH', flash: { text: 'Salvo nos favoritos', kind: 'ok' } })
                } else {
                  dispatch({ type: 'SET_FLASH', flash: { text: 'Já está nos favoritos', kind: 'ok' } })
                }
              } catch {}
              setLongPressMenu(false)
            }}>
              <Icon name="star-fill" /> Salvar nos favoritos
            </button>
          )}
          <button className="lp-item lp-cancel" onClick={() => setLongPressMenu(false)}>
            <Icon name="x" /> Cancelar
          </button>
        </div>
      </div>,
      document.body
    )
  }

  switch (item.type) {
    case 'compacted':
      // Marcador visual de compactação de contexto — tudo acima continua acessível (BUG 1)
      return (
        <div ref={ref} data-msg-index={dataMsgIndex}
          style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--muted)', fontSize: 12, margin: '4px 0' }}
          title={item.text}>
          <div style={{ flex: 1, height: 1, background: 'var(--border)' }} />
          <span>⟲ Contexto compactado aqui</span>
          <div style={{ flex: 1, height: 1, background: 'var(--border)' }} />
        </div>
      )

    case MSG_TYPE.SYS:
      return <div ref={ref} data-msg-index={dataMsgIndex} className="msg sys"><IconText text={item.text} /></div>

    case MSG_TYPE.USER:
      return (
        <div ref={ref} data-msg-index={dataMsgIndex} className="flex justify-end items-end gap-2"
          onTouchStart={onMsgTouchStart} onTouchEnd={onMsgTouchEnd} onTouchMove={onMsgTouchMove}
          title={item.ts ? formatTs(item.ts) : undefined}
        >
          <div
            className={`relative rounded-xl px-4 py-2.5 group ${editing ? 'w-full max-w-2xl' : 'max-w-lg'}`}
            style={{ background: 'var(--z800)' }}
            data-testid={editing ? 'edit-box' : 'user-msg'}
          >
            {editing ? (
              <div className="edit-box">
                <textarea
                  className="edit-ta" autoFocus rows={Math.min(10, Math.max(3, draft.split('\n').length))} value={draft}
                  onChange={e => setDraft(e.target.value)} data-testid="edit-textarea" aria-label="Editar mensagem"
                  onKeyDown={e => {
                    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); submitEdit() }
                    if (e.key === 'Escape') setEditing(false)
                  }}
                />
                <div className="edit-warn" data-testid="edit-warn" role="note">
                  <Icon name="warn" size="sm" />
                  <span>
                    A conversa continua a partir desta mensagem e as respostas seguintes saem do ramo atual (a versão anterior fica em “‹ 1/2 ›”).
                    {' '}<strong>Arquivos que o Claude já alterou no disco não voltam ao estado anterior.</strong>
                    {(Array.isArray(item.attachments) && item.attachments.length > 0) || (item.file_names && item.file_names.length > 0)
                      ? ' Os anexos desta mensagem não são reenviados.' : ''}
                  </span>
                </div>
                <div className="edit-actions">
                  <button className="edit-btn" onClick={() => setEditing(false)} data-testid="edit-cancel" disabled={sendingEdit}>Cancelar</button>
                  <button className="edit-btn edit-btn-primary" onClick={submitEdit} data-testid="edit-send" disabled={sendingEdit || !draft.trim()}>
                    {sendingEdit ? <Icon name="working" size="sm" /> : <Icon name="send" size="sm" />} Enviar
                  </button>
                </div>
              </div>
            ) : (
            <p className="text-sm leading-relaxed" style={{ color: 'var(--z200)', margin: 0, whiteSpace: 'pre-wrap' }}>
              {item.text}
            </p>
            )}
            {/* Anexos reais gravados no projeto (<projeto>/.orbita/attachments) */}
            {Array.isArray(item.attachments) && item.attachments.length > 0 && tabKey && (
              <div className="mt-1.5 flex flex-col gap-1.5">
                {/* "Mostrar na pasta" abre o Explorer NO SERVIDOR — some em acesso remoto (#1) */}
                {item.attachments.map((a, i) => {
                  const isImg = IMAGE_EXT.test(a.name || a.rel || '')
                  const isPdf = /\.pdf$/i.test(a.name || a.rel || '')
                  const viewUrl = `/api/attachment_view?key=${encodeURIComponent(tabKey)}&rel=${encodeURIComponent(a.rel)}&t=${encodeURIComponent(T)}`
                  const sizeTxt = a.size ? (a.size < 1024*1024 ? (a.size/1024).toFixed(0)+' KB' : (a.size/1024/1024).toFixed(1)+' MB') : ''
                  const isLocalHost = typeof window !== 'undefined' && /^(localhost|127\.0\.0\.1|\[::1\])$/.test(window.location.hostname)
                  async function reveal() {
                    try {
                      const r = await api('/api/attachment_reveal', { key: tabKey, rel: a.rel })
                      if (r && r.error) throw new Error(r.error)
                    } catch (e) {
                      dispatch({ type: 'SET_FLASH', flash: { text: 'Arquivo indisponível (pode ter sido removido/movido)', kind: 'err', duration: 4000 } })
                    }
                  }
                  return (
                    <div key={'att'+i} className="flex flex-col gap-1">
                      {(isImg || isPdf) && (
                        /* PDF: thumbnail da 1ª página se o servidor tiver pypdfium2;
                           senão o InlineImage cai no fallback (chip). (#7) */
                        <InlineImage src={viewUrl + '&w=640'} alt={a.name}
                          images={[{ src: viewUrl, alt: a.name }]} index={0} />
                      )}
                      <div className="flex items-center gap-1.5 text-xs flex-wrap" style={{ color: 'var(--z400)' }}>
                        <Paperclip size={11} />
                        <span title={a.rel}>{a.name}{sizeTxt ? ` · ${sizeTxt}` : ''}{a.mode === 'file_summary' ? ' · resumo' : ''}</span>
                        <button className="att-action" title="Abrir o arquivo"
                          onClick={() => { try { window.open(viewUrl, '_blank', 'noopener') } catch {} }}
                          style={{ background:'transparent', border:'none', color:'rgb(96 165 250)', cursor:'pointer', padding:'0 2px' }}>Abrir</button>
                        {isLocalHost && (
                          <button className="att-action" title="Mostrar na pasta (abre no computador do servidor)"
                            onClick={reveal}
                            style={{ background:'transparent', border:'none', color:'rgb(96 165 250)', cursor:'pointer', padding:'0 2px' }}>Mostrar na pasta</button>
                        )}
                        <button className="att-action" title="Copiar caminho relativo"
                          onClick={() => { try { navigator.clipboard.writeText(a.rel) } catch {} }}
                          style={{ background:'transparent', border:'none', color:'rgb(96 165 250)', cursor:'pointer', padding:'0 2px' }}>Copiar caminho</button>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
            {/* Arquivos anexados (emitidos pelo backend como file_names) */}
            {Array.isArray(item.file_names) && item.file_names.length > 0 && (
              <>
                {/* Imagens: exibidas inline (galeria navegável no lightbox) */}
                {(() => {
                  const imgs = item.file_names
                    .filter(f => IMAGE_EXT.test(f))
                    .map(fname => ({
                      src: `/api/upload_view?name=${encodeURIComponent(fname)}&t=${encodeURIComponent(T)}`,
                      alt: fname,
                    }))
                  return imgs.map((im, i) => (
                    <div key={'img' + i} className="mt-1.5">
                      <InlineImage src={im.src} alt={im.alt} images={imgs} index={i} />
                    </div>
                  ))
                })()}
                {/* Demais arquivos: chip com nome */}
                {item.file_names.filter(f => !IMAGE_EXT.test(f)).length > 0 && (
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {item.file_names.filter(f => !IMAGE_EXT.test(f)).map((fname, i) => (
                      <span key={i} className="flex items-center gap-1 text-xs px-1.5 py-0.5 rounded" style={{ background: 'var(--z700)', color: 'var(--z400)' }}>
                        <Paperclip size={10} />
                        {fname}
                      </span>
                    ))}
                  </div>
                )}
              </>
            )}
            {/* Retrocompat: item.file_path antigo (campo único) */}
            {!item.file_names && item.file_path && (
              <span className="mt-1.5 flex items-center gap-1.5 text-xs" style={{ color: 'var(--z500)' }}>
                <Paperclip size={12} />
                {item.file_path.split(/[\\/]/).pop()}
              </span>
            )}
            {editGroup && editGroup.total > 1 && !editing && (
              <div className="edit-nav" data-testid="edit-nav">
                <button onClick={() => switchVersion(-1)} disabled={editGroup.active === 0} aria-label="Versão anterior" title="Versão anterior"><Icon name="chevron-left" size="sm" /></button>
                <span data-testid="edit-nav-label">{editGroup.active + 1}/{editGroup.total}</span>
                <button onClick={() => switchVersion(1)} disabled={editGroup.active >= editGroup.total - 1} aria-label="Próxima versão" title="Próxima versão"><Icon name="chevron-right" size="sm" /></button>
              </div>
            )}
            {canEdit && !editing && (
              <button
                className="absolute -bottom-5 right-0 opacity-0 group-hover:opacity-100 transition-opacity text-xs edit-pencil"
                onClick={startEdit}
                title={editBlocked ? 'O Claude está trabalhando — espere terminar para editar' : 'Editar mensagem'}
                aria-label="Editar mensagem" data-testid="edit-btn" aria-disabled={editBlocked}
                style={{ background: 'transparent', border: 'none', cursor: editBlocked ? 'not-allowed' : 'pointer', color: 'var(--z500)', padding: '2px 4px', opacity: editBlocked ? 0.4 : undefined }}
              >
                <Icon name="edit" />
              </button>
            )}
          </div>
          {/* Avatar do usuário */}
          <div
            style={{ width: 28, height: 28, borderRadius: '50%', background: 'var(--z700)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}
            title="Você"
          >
            <User size={14} color="var(--z400)" />
          </div>
          <LongPressMenu />
        </div>
      )

    case MSG_TYPE.ASSISTANT: {
      const mentionedFiles = extractMentionedFiles(item.text)
      const absPaths = extractAbsolutePaths(item.text)
      const COLLAPSE_LIMIT = 1200
      const isLong = (item.text || '').length > COLLAPSE_LIMIT
      const showFull = !isLong || expanded
      return (
        <div
          ref={ref}
          data-msg-index={dataMsgIndex}
          className="group"
          onTouchStart={onMsgTouchStart} onTouchEnd={onMsgTouchEnd} onTouchMove={onMsgTouchMove}
          style={{ paddingBottom: 4 }}
          title={item.ts ? formatTs(item.ts) : undefined}
        >
          {/* Header: avatar laranja + "Claude" — oculto quando agrupado */}
          {!isGrouped && (
            <div className="mb-2 flex items-center gap-2 text-xs" style={{ color: 'var(--z500)' }}>
              <span
                className="flex items-center justify-center rounded"
                style={{ width: 18, height: 18, background: 'rgb(234 88 12)', flexShrink: 0 }}
              >
                <Sparkles size={10} color="white" />
              </span>
              <span>Claude</span>
              {/* Modelo REAL que gerou esta resposta (#1) */}
              {item.model && (
                <>
                  <span style={{ color: 'var(--z700)' }}>·</span>
                  <span title={item.model} style={{ color: 'var(--z500)' }}>
                    {prettyModelId(item.model)}
                  </span>
                </>
              )}
              {item.name && (
                <>
                  <span style={{ color: 'var(--z700)' }}>·</span>
                  <span className="flex items-center gap-1">
                    <FileText size={12} />
                    {item.name}
                  </span>
                </>
              )}
            </div>
          )}

          {/* Conteúdo markdown com font-serif */}
          <div className="msg-claude-body" style={{ fontFamily: 'Georgia, Cambria, "Times New Roman", serif', fontSize: 'var(--msg-font-size, 15px)', lineHeight: 1.7, color: 'var(--z200)' }}>
            <ReactMarkdown remarkPlugins={[remarkGfm]} components={makeMdComponents(tabKey)}>
              {showFull ? item.text : item.text.slice(0, COLLAPSE_LIMIT)}
            </ReactMarkdown>
            {isStreaming && <span className="typing-cursor" aria-hidden="true" />}
          </div>

          {isLong && (
            <button className="expand-btn" onClick={() => setExpanded(e => !e)}>
              {expanded ? <><Icon name="chevron-up" />{" recolher"}</> : <><Icon name="chevron-down" />{" ver resposta completa"}</>}
            </button>
          )}

          {mentionedFiles.length > 0 && <GeneratedFiles paths={mentionedFiles} tabKey={tabKey} />}

          {absPaths.length > 0 && (
            <div style={{ marginTop: 8, display: 'flex', flexDirection: 'column', gap: 4 }}>
              {absPaths.map(p => (
                <AbsPathDownloadBtn key={p} filePath={p} tabKey={tabKey} />
              ))}
              {absPaths.length > 1 && <DownloadAllBtn paths={absPaths} />}
            </div>
          )}

          {/* Rodapé: copiar (aparece no hover) */}
          <div className="mt-2 flex items-center justify-end gap-3 text-xs" style={{ color: 'var(--z600)' }}>
            {item.id && tabKey && !isStreaming && <BrainSendButton tabKey={tabKey} scope="message" msgId={item.id} className="bs-msg-btn" testid="msg-brainsend" label="Enviar ao Brain" />}
            <button
              className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity hover:text-zinc-300 focus:outline-none"
              onClick={copyText}
              title="Copiar mensagem inteira"
              style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'inherit', padding: 0 }}
            >
              {copyState === 'ok' ? <Check size={12} /> : <Copy size={12} />}
              {copyState === 'ok' ? 'copiado' : 'copiar'}
            </button>
            {item.text && <TtsButton mode="bare" id={'tab:' + (tabKey || '') + ':' + (item.id || item.seq || item.ts || (item.text || '').length)} text={item.text} streaming={!!isStreaming} />}
          </div>

          <LongPressMenu />
        </div>
      )
    }

    case MSG_TYPE.TOOL: {
      const hasDiff = Array.isArray(item.diff) && item.diff.length > 0
      return (
        <div ref={ref} className="msg tool">
          <span><Icon name="wrench" /> {item.name + '\n' + (item.summary || '')}</span>
          <FileActions filePath={item.file_path} tabKey={tabKey} toolName={item.name} />
          {hasDiff && (
            <>
              <button className="expand-btn" onClick={() => setExpanded(e => !e)}>
                {expanded ? <><Icon name="chevron-up" />{" ocultar alterações"}</> : <><Icon name="chevron-down" />{" ver alterações"}</>}
              </button>
              {expanded && (
                <pre className="tool-diff">
                  {item.diff.map((ln, i) => {
                    const cls = ln.startsWith('+') ? 'diff-add'
                      : ln.startsWith('-') ? 'diff-del'
                      : ln.startsWith('@@') ? 'diff-hunk' : 'diff-ctx'
                    return <div key={i} className={cls}>{ln || ' '}</div>
                  })}
                </pre>
              )}
            </>
          )}
        </div>
      )
    }

    case 'result_out': {
      const LIMIT = 600
      const full = item.text || ''
      const needsExpand = full.length > LIMIT && !expanded
      const display = needsExpand ? full.slice(0, LIMIT) + ' …' : full
      return (
        <div ref={ref} className="msg out">
          {display}
          {full.length > LIMIT && (
            <button
              className="expand-btn"
              onClick={() => setExpanded(e => !e)}
            >
              {expanded ? <><Icon name="chevron-up" />{" recolher"}</> : <><Icon name="chevron-down" />{" ver tudo"}</>}
            </button>
          )}
        </div>
      )
    }

    case MSG_TYPE.ERROR:
      if (item.kind && item.title) {
        // Órbita P1.1: erro classificado (versão, contexto, compactação, auth, limite, rede...)
        return (
          <div ref={ref} className="msg err-card" data-testid="err-card" data-kind={item.kind}>
            <h4>{item.title}</h4>
            <div>{String(item.text || '').replace(item.title + ' — ', '')}</div>
            {item.next_step && <div style={{ marginTop: 4 }}><b>O que fazer:</b> {item.next_step}</div>}
            {item.details && <details><summary>Detalhes técnicos</summary>{item.details}</details>}
          </div>
        )
      }
      return <div ref={ref} className="msg err"><IconText text={item.text} /></div>

    default:
      return null
  }
})

export default memo(Message)
