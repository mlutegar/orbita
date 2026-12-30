import React, { useState, useEffect, useRef, useCallback } from 'react'
import Icon from '../Icon'
import { pfUrl } from './filesApi'

// pdf.js (build "legacy": roda em iOS/Safari antigos e no WebView do app desktop).
// Escolhido em vez do leitor nativo porque o PWA do iPhone só mostra a 1ª página de um <iframe> com PDF.
let pdfjsPromise = null
let noWorker = false
// P64: confere se o worker chega como JavaScript. Se não chegar (tipo MIME errado, cache antigo,
// arquivo ausente), o pdf.js roda sem worker, com o código do worker dentro do próprio bundle
// (globalThis.pdfjsWorker). Tem de ser decidido ANTES do 1º getDocument: o pdf.js guarda a falha.
async function workerOk(url) {
  try {
    const r = await fetch(url, { cache: 'no-store' })
    return r.ok && /javascript|ecmascript/i.test(r.headers.get('content-type') || '')
  } catch { return false }
}
function loadPdfjs() {
  if (!pdfjsPromise) {
    pdfjsPromise = Promise.all([
      import('pdfjs-dist/legacy/build/pdf.mjs'),
      import('pdfjs-dist/legacy/build/pdf.worker.min.mjs?url'),
    ]).then(async ([lib, worker]) => {
      lib.GlobalWorkerOptions.workerSrc = worker.default
      if (!(await workerOk(worker.default))) {
        const m = await import('pdfjs-dist/legacy/build/pdf.worker.min.mjs')
        globalThis.pdfjsWorker = m
        noWorker = true
      }
      return lib
    })
  }
  return pdfjsPromise
}

const MAX_CANVAS_PIXELS = 12_000_000     // limite do canvas no iOS

function PdfPage({ pdf, num, scale, hits, current, root }) {
  const canvasRef = useRef(null)
  const boxRef = useRef(null)
  const [size, setSize] = useState(null)
  const [visible, setVisible] = useState(false)
  const [rects, setRects] = useState([])

  // tamanho do espaço reservado (sem renderizar) para a rolagem não pular
  useEffect(() => {
    let dead = false
    pdf.getPage(num).then(p => {
      if (dead) return
      const v = p.getViewport({ scale })
      setSize({ w: Math.floor(v.width), h: Math.floor(v.height) })
    })
    return () => { dead = true }
  }, [pdf, num, scale])

  useEffect(() => {
    const el = boxRef.current
    if (!el || typeof IntersectionObserver === 'undefined') { setVisible(true); return }
    const io = new IntersectionObserver(es => es.forEach(e => setVisible(e.isIntersecting)), { root, rootMargin: '600px 0px' })
    io.observe(el)
    return () => io.disconnect()
  }, [root])

  useEffect(() => {
    if (!visible || !size) return
    let task = null, dead = false
    pdf.getPage(num).then(page => {
      if (dead) return
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      let cs = scale * dpr
      let vp = page.getViewport({ scale: cs })
      if (vp.width * vp.height > MAX_CANVAS_PIXELS) {
        cs *= Math.sqrt(MAX_CANVAS_PIXELS / (vp.width * vp.height))
        vp = page.getViewport({ scale: cs })
      }
      const c = canvasRef.current
      if (!c) return
      c.width = Math.floor(vp.width); c.height = Math.floor(vp.height)
      task = page.render({ canvasContext: c.getContext('2d'), viewport: vp })
      task.promise.catch(() => {})
    })
    return () => { dead = true; try { task?.cancel() } catch { /* nada */ } }
  }, [visible, size, pdf, num, scale])

  // retângulos de destaque da busca
  useEffect(() => {
    let dead = false
    if (!hits || !hits.q) { setRects([]); return }
    Promise.all([pdf.getPage(num), pdf.getPage(num).then(p => p.getTextContent())]).then(([page, tc]) => {
      if (dead) return
      const vp = page.getViewport({ scale })
      const out = []
      const q = hits.q.toLowerCase()
      for (const it of tc.items) {
        const s = (it.str || '').toLowerCase()
        let from = 0, i
        while (q && (i = s.indexOf(q, from)) >= 0) {
          const t = it.transform
          const x = t[4] + (it.width * i) / Math.max(1, s.length)
          const w = (it.width * q.length) / Math.max(1, s.length)
          const [vx, vy] = vp.convertToViewportPoint(x, t[5])
          const h = (it.height || Math.abs(t[3]) || 10) * scale
          out.push({ x: vx, y: vy - h, w: w * scale, h })
          from = i + q.length
        }
      }
      setRects(out)
    })
    return () => { dead = true }
  }, [hits, pdf, num, scale])

  return (
    <div ref={boxRef} className="pf-pdf-page" data-page={num} style={size ? { width: size.w, height: size.h } : { width: 600, height: 780 }}>
      <canvas ref={canvasRef} style={{ width: '100%', height: '100%' }} />
      {rects.map((r, i) => (
        <span key={i} className={'pf-pdf-hit' + (current ? ' cur' : '')} style={{ left: r.x, top: r.y, width: r.w, height: r.h }} />
      ))}
    </div>
  )
}

/** PDF embutido: páginas, zoom, ajustar largura e busca de texto. */
export default function PdfViewer({ project, rel, version, src }) {
  const [pdf, setPdf] = useState(null)
  const [err, setErr] = useState('')
  const [notice, setNotice] = useState(false)
  const [loading, setLoading] = useState(true)
  const [scale, setScale] = useState(1)
  const [fit, setFit] = useState(true)
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [matches, setMatches] = useState([])   // páginas com resultado
  const [mi, setMi] = useState(0)
  const [searchOpen, setSearchOpen] = useState(false)
  const [baseW, setBaseW] = useState(612)
  const scroller = useRef(null)
  const [rootEl, setRootEl] = useState(null)

  useEffect(() => {
    let dead = false, doc = null
    setLoading(true); setErr(''); setPdf(null)
    ;(async () => {
      try {
        const lib = await loadPdfjs()
        const r = await fetch(src || pfUrl('raw', project, rel, { v: version }), { cache: 'no-store' })
        if (!r.ok) throw new Error(r.status === 404 ? 'Arquivo não encontrado' : 'Não foi possível abrir o PDF')
        const data = new Uint8Array(await r.arrayBuffer())
        doc = await lib.getDocument({ data }).promise
        if (dead) return
        setNotice(noWorker)
        const p1 = await doc.getPage(1)
        setBaseW(p1.getViewport({ scale: 1 }).width)
        setPdf(doc)
      } catch (e) {
        if (!dead) setErr(e?.message || 'Não foi possível abrir o PDF')
      } finally {
        if (!dead) setLoading(false)
      }
    })()
    return () => { dead = true; try { doc?.destroy() } catch { /* nada */ } }
  }, [project, rel, version])

  // ajustar à largura
  useEffect(() => {
    if (!fit || !rootEl) return
    const calc = () => setScale(Math.max(0.3, Math.min(3, (rootEl.clientWidth - 24) / baseW)))
    calc()
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(calc) : null
    ro?.observe(rootEl)
    return () => ro?.disconnect()
  }, [fit, rootEl, baseW])

  function goPage(n) {
    if (!pdf) return
    const p = Math.max(1, Math.min(pdf.numPages, n))
    setPage(p)
    const el = scroller.current?.querySelector(`[data-page="${p}"]`)
    if (el) scroller.current.scrollTo({ top: el.offsetTop - 8, behavior: 'auto' })
  }

  // página atual pela rolagem
  const onScroll = useCallback(() => {
    const sc = scroller.current
    if (!sc) return
    const mid = sc.scrollTop + sc.clientHeight / 3
    let cur = 1
    sc.querySelectorAll('.pf-pdf-page').forEach(el => { if (el.offsetTop <= mid) cur = Number(el.dataset.page) })
    setPage(cur)
  }, [])

  async function runSearch(text) {
    setQ(text)
    if (!pdf || !text.trim()) { setMatches([]); return }
    const out = []
    const needle = text.trim().toLowerCase()
    for (let n = 1; n <= pdf.numPages; n++) {
      const tc = await (await pdf.getPage(n)).getTextContent()
      if (tc.items.map(i => i.str).join(' ').toLowerCase().includes(needle)) out.push(n)
    }
    setMatches(out); setMi(0)
    if (out.length) goPage(out[0])
  }
  function stepMatch(d) {
    if (!matches.length) return
    const n = (mi + d + matches.length) % matches.length
    setMi(n); goPage(matches[n])
  }

  if (err) return <div className="pf-empty"><Icon name="warn" size="lg" /><div>{err}</div></div>

  return (
    <div className="pf-pdf">
      <div className="pf-img-bar">
        <button className="pf-btn" onClick={() => goPage(page - 1)} disabled={!pdf || page <= 1} aria-label="Página anterior"><Icon name="chevron-up" /></button>
        <span className="pf-img-pct" data-testid="pdf-page">{pdf ? `${page} / ${pdf.numPages}` : '–'}</span>
        <button className="pf-btn" onClick={() => goPage(page + 1)} disabled={!pdf || page >= pdf.numPages} aria-label="Próxima página"><Icon name="chevron-down" /></button>
        <span className="pf-sep" />
        <button className="pf-btn" onClick={() => { setFit(false); setScale(s => Math.max(0.3, +(s - 0.15).toFixed(2))) }} aria-label="Diminuir zoom">−</button>
        <span className="pf-img-pct" data-testid="pdf-zoom">{Math.round(scale * 100)}%</span>
        <button className="pf-btn" onClick={() => { setFit(false); setScale(s => Math.min(4, +(s + 0.15).toFixed(2))) }} aria-label="Aumentar zoom">+</button>
        <button className={'pf-btn pf-btn-txt' + (fit ? ' on' : '')} onClick={() => setFit(true)}>Largura</button>
        <button className={'pf-btn' + (searchOpen ? ' on' : '')} onClick={() => setSearchOpen(o => !o)} title="Buscar no PDF" aria-label="Buscar no PDF"><Icon name="search" /></button>
      </div>
      {searchOpen && (
        <div className="pf-img-bar pf-pdf-search">
          <input className="pf-input" autoFocus placeholder="Buscar no PDF…" value={q}
            onChange={e => runSearch(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter') stepMatch(e.shiftKey ? -1 : 1) }} />
          <span className="pf-img-pct" data-testid="pdf-matches">{q.trim() ? (matches.length ? `${mi + 1}/${matches.length} pág.` : 'nada') : ''}</span>
          <button className="pf-btn" onClick={() => stepMatch(-1)} disabled={!matches.length} aria-label="Resultado anterior"><Icon name="chevron-up" /></button>
          <button className="pf-btn" onClick={() => stepMatch(1)} disabled={!matches.length} aria-label="Próximo resultado"><Icon name="chevron-down" /></button>
        </div>
      )}
      {notice && <div className="pf-img-bar" data-testid="pdf-noworker" style={{ fontSize: 12, opacity: 0.7 }}>Modo compatível: o PDF pode abrir mais devagar.</div>}
      <div className="pf-pdf-scroll" ref={el => { scroller.current = el; if (el !== rootEl) setRootEl(el) }} onScroll={onScroll}>
        {loading && <div className="pf-empty"><Icon name="working" /> Abrindo PDF…</div>}
        {pdf && Array.from({ length: pdf.numPages }, (_, i) => i + 1).map(n => (
          <PdfPage key={n} pdf={pdf} num={n} scale={scale} root={rootEl}
            hits={q.trim() && matches.includes(n) ? { q: q.trim() } : null}
            current={matches[mi] === n} />
        ))}
      </div>
    </div>
  )
}
