import React, { useState, useEffect, useRef, useCallback } from 'react'
import Icon from '../Icon'
import { pfUrl, pfGet } from './filesApi'
import { dirName, baseName, kindOf } from '../../utils/fileKinds'

const ZOOMS = [0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8]

/** Imagem com zoom, ajustar à tela, tamanho real, fundo xadrez e navegação entre as imagens da pasta. */
export default function ImageViewer({ project, rel, version, onNavigate }) {
  const [mode, setMode] = useState('fit')           // fit | actual | zoom
  const [scale, setScale] = useState(1)
  const [nat, setNat] = useState(null)              // { w, h }
  const [failed, setFailed] = useState(false)
  const [siblings, setSiblings] = useState([])      // imagens da mesma pasta
  const wrap = useRef(null)
  const src = pfUrl('raw', project, rel, { v: version })

  useEffect(() => { setMode('fit'); setScale(1); setNat(null); setFailed(false) }, [rel])

  useEffect(() => {
    let dead = false
    pfGet('tree', project, { dir: dirName(rel) }).then(r => {
      if (dead || !r.ok) return
      setSiblings((r.data.items || []).filter(i => !i.dir && kindOf(i.name) === 'image').map(i => i.rel))
    })
    return () => { dead = true }
  }, [project, rel])

  const idx = siblings.indexOf(rel)
  const goto = useCallback((d) => {
    if (idx < 0 || siblings.length < 2) return
    onNavigate?.(siblings[(idx + d + siblings.length) % siblings.length])
  }, [idx, siblings, onNavigate])

  // setas do teclado / + - 0
  useEffect(() => {
    function onKey(e) {
      if (e.target && /input|textarea/i.test(e.target.tagName)) return
      if (e.key === 'ArrowLeft') goto(-1)
      else if (e.key === 'ArrowRight') goto(1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [goto])

  function fitScale() {
    const el = wrap.current
    if (!el || !nat) return 1
    return Math.min(1, (el.clientWidth - 24) / nat.w, (el.clientHeight - 24) / nat.h)
  }
  function zoomBy(dir) {
    const cur = mode === 'zoom' ? scale : mode === 'actual' ? 1 : fitScale()
    const list = ZOOMS
    let next = dir > 0 ? list.find(z => z > cur + 0.001) : [...list].reverse().find(z => z < cur - 0.001)
    if (!next) next = dir > 0 ? list[list.length - 1] : list[0]
    setScale(next); setMode('zoom')
  }
  const shown = mode === 'fit' ? fitScale() : mode === 'actual' ? 1 : scale
  const pct = Math.round(shown * 100)

  const imgStyle = mode === 'fit'
    ? { maxWidth: 'calc(100% - 24px)', maxHeight: 'calc(100% - 24px)', width: 'auto', height: 'auto' }
    : nat ? { width: nat.w * shown, height: nat.h * shown, maxWidth: 'none' } : {}

  return (
    <div className="pf-img">
      <div className="pf-img-bar">
        {siblings.length > 1 && (
          <>
            <button className="pf-btn" onClick={() => goto(-1)} title="Imagem anterior da pasta" aria-label="Imagem anterior"><Icon name="chevron-left" /></button>
            <span className="pf-img-count">{idx + 1} / {siblings.length}</span>
            <button className="pf-btn" onClick={() => goto(1)} title="Próxima imagem da pasta" aria-label="Próxima imagem"><Icon name="chevron-right" /></button>
            <span className="pf-sep" />
          </>
        )}
        <button className="pf-btn" onClick={() => zoomBy(-1)} title="Diminuir" aria-label="Diminuir zoom">−</button>
        <span className="pf-img-pct" data-testid="img-zoom">{pct}%</span>
        <button className="pf-btn" onClick={() => zoomBy(1)} title="Aumentar" aria-label="Aumentar zoom">+</button>
        <button className={'pf-btn pf-btn-txt' + (mode === 'fit' ? ' on' : '')} onClick={() => setMode('fit')} title="Ajustar à tela">Ajustar</button>
        <button className={'pf-btn pf-btn-txt' + (mode === 'actual' ? ' on' : '')} onClick={() => setMode('actual')} title="Tamanho real (100%)">100%</button>
        {nat && <span className="pf-img-dim">{nat.w}×{nat.h}</span>}
      </div>
      <div className="pf-img-stage" ref={wrap} data-mode={mode}>
        {failed ? (
          <div className="pf-empty"><Icon name="image" size="lg" /><div>Não foi possível exibir esta imagem</div></div>
        ) : (
          <img
            key={rel + version}
            src={src}
            alt={baseName(rel)}
            className="pf-img-el"
            style={imgStyle}
            draggable={false}
            onLoad={e => setNat({ w: e.currentTarget.naturalWidth || 300, h: e.currentTarget.naturalHeight || 300 })}
            onError={() => setFailed(true)}
            onDoubleClick={() => setMode(m => (m === 'fit' ? 'actual' : 'fit'))}
          />
        )}
      </div>
    </div>
  )
}
