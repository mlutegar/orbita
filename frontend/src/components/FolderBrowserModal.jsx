import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { useUiActions } from '../context/UiActionsContext'
import { BadgeList } from './ProjectBadges'
import Icon from './Icon'

const CSS = `
.fb-box{max-width:520px;width:100%;max-height:88vh;display:flex;flex-direction:column;padding:16px}
.fb-crumbs{display:flex;flex-wrap:wrap;align-items:center;gap:2px;font-size:12px;color:var(--muted);margin:6px 0 8px}
.fb-crumb{background:none;border:0;color:var(--blue,#7c5cff);padding:3px 4px;border-radius:6px;font:inherit;cursor:pointer}
.fb-crumb:last-child{color:var(--fg);font-weight:600;cursor:default}
.fb-tools{display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap}
.fb-list{flex:1;min-height:160px;overflow-y:auto;border:1px solid var(--border,var(--z700));border-radius:10px}
.fb-row{display:flex;align-items:center;gap:8px;width:100%;padding:11px 12px;background:none;border:0;
  border-bottom:1px solid var(--border,var(--z700));color:var(--fg);font:inherit;text-align:left;cursor:pointer}
.fb-row:last-child{border-bottom:0}
.fb-row:hover,.fb-row:focus-visible{background:rgba(124,92,255,.10);outline:none}
.fb-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fb-empty{padding:26px 14px;text-align:center;color:var(--muted);font-size:13px}
.fb-actions{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
.fb-actions .confirm-btn{flex:1;min-width:120px}
.fb-err{color:var(--red,#f87171);font-size:13px;margin:6px 0}
.fb-cur{font-size:11px;color:var(--muted);word-break:break-all;margin-top:6px}
`

/**
 * Navegador de pastas do próprio Órbita (PC e celular). Só mostra pastas.
 *
 * props:
 *  - mode: 'open' (Abrir aqui + Adicionar como pasta de projetos) | 'root' (só adicionar)
 *  - onOpen(path), onAddRoot(path): resolvem a ação; o modal fecha depois.
 *  - onClose()
 */
export default function FolderBrowserModal({ mode = 'open', initialPath = '', title = '', onOpen, onAddRoot, onClose }) {
  const { invoke } = useUiActions()
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(false)
  const [showHidden, setShowHidden] = useState(false)
  const [picking, setPicking] = useState(false)
  const boxRef = useRef(null)

  const load = useCallback(async (path, hidden) => {
    setLoading(true); setErr('')
    try {
      const qs = new URLSearchParams()
      if (path) qs.set('path', path)
      if (hidden) qs.set('show_hidden', '1')
      const r = await apiFetch('/api/browse?' + qs.toString(), { timeout: 12000 })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) { setErr(r.status === 403 ? 'Esta pasta não está liberada para o Órbita.' : (d.error || 'Erro ao abrir a pasta.')); return }
      setData(d)
    } catch { setErr('Não foi possível listar as pastas.') }
    finally { setLoading(false) }
  }, [])

  useEffect(() => { load(initialPath, false) }, [load, initialPath])
  useEffect(() => {
    const onKey = e => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    boxRef.current?.focus()
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  function go(path) { load(path, showHidden) }
  function toggleHidden() {
    const next = !showHidden
    setShowHidden(next)
    load(data?.path, next)
  }

  async function nativePick() {
    setPicking(true); setErr('')
    try {
      const r = await api('/api/pick_folder', {}, { timeout: 0, noRetry: true })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) { setErr(d.error || 'O seletor do sistema não abriu. Use o navegador abaixo.'); return }
      if (d.cancelled || !d.path) return
      if (mode === 'root') { await onAddRoot?.(d.path); onClose(); return }
      if (d.allowed) { onOpen?.(d.path); onClose(); return }
      const ok = await invoke('confirm', {
        title: 'Pasta fora das permitidas',
        message: `“${d.path}” ainda não é uma pasta de projetos. Adicionar como pasta de projetos e abrir?`,
        confirmLabel: 'Adicionar e abrir',
      })
      if (ok) { await onAddRoot?.(d.path, { thenOpen: true }); onClose() }
    } catch { setErr('O seletor do sistema não respondeu.') }
    finally { setPicking(false) }
  }

  const cur = data?.path
  return (
    <div className="modal-overlay confirm-overlay" onClick={onClose}>
      <style>{CSS}</style>
      <div className="confirm-box fb-box" ref={boxRef} tabIndex={-1} role="dialog" aria-modal="true"
           aria-label="Escolher pasta" onClick={e => e.stopPropagation()}>
        <div className="confirm-title"><Icon name="folder-open" /> {title || (mode === 'root' ? 'Escolher pasta de projetos' : 'Abrir pasta')}</div>

        {data && (
          <div className="fb-crumbs" aria-label="Caminho">
            {data.crumbs.map((c, i) => (
              <React.Fragment key={c.path}>
                {i > 0 && <span>›</span>}
                <button className="fb-crumb" disabled={i === data.crumbs.length - 1}
                        onClick={() => go(c.path)}>{c.name}</button>
              </React.Fragment>
            ))}
          </div>
        )}

        <div className="fb-tools">
          {data && !data.is_root && (
            <button className="confirm-btn" onClick={() => go(data.parent)}><Icon name="arrow-up" /> Subir</button>
          )}
          <button className={'confirm-btn' + (showHidden ? ' confirm-btn--primary' : '')}
                  aria-pressed={showHidden} onClick={toggleHidden}>
            {showHidden ? <>{"Mostrar ocultas "}<Icon name="check" /></> : 'Mostrar ocultas'}
          </button>
          {data?.native && (
            <button className="confirm-btn" onClick={nativePick} disabled={picking}
                    title="Abre o seletor de pastas do Windows/Mac">
              {picking ? 'Aguardando…' : <><Icon name="monitor" />{" Seletor do sistema"}</>}
            </button>
          )}
        </div>

        {err && <div className="fb-err" role="alert">{err}</div>}

        <div className="fb-list">
          {loading && !data && <div className="fb-empty">Carregando…</div>}
          {data && data.entries.length === 0 && !loading && (
            <div className="fb-empty">Nenhuma subpasta aqui.</div>
          )}
          {data && data.entries.map(e => (
            <button key={e.path} className="fb-row" onClick={() => go(e.path)}>
              <span aria-hidden><Icon name="folder" /></span>
              <span className="fb-name">{e.name}</span>
              <BadgeList badges={e.badges} />
              <span aria-hidden style={{ color: 'var(--muted)' }}>›</span>
            </button>
          ))}
        </div>
        {cur && <div className="fb-cur" title={cur}>{cur}</div>}

        <div className="fb-actions">
          {mode === 'open' && (
            <button className="confirm-btn confirm-btn--primary" disabled={!cur}
                    onClick={() => { onOpen?.(cur); onClose() }}>Abrir aqui</button>
          )}
          <button className={'confirm-btn' + (mode === 'root' ? ' confirm-btn--primary' : '')} disabled={!cur}
                  onClick={async () => { await onAddRoot?.(cur); onClose() }}>
            {mode === 'root' ? 'Usar esta pasta' : 'Adicionar como pasta de projetos'}
          </button>
          <button className="confirm-btn confirm-btn--cancel" onClick={onClose}>Fechar</button>
        </div>
      </div>
    </div>
  )
}
