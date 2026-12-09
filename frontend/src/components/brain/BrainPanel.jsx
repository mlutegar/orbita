// Brain-P2 — painel Brain (lado direito). O ChatGPT NÃO pode ser embutido (CSP frame-ancestors), então o painel é o
// "centro de controle" da conversa real: abrir, importar prompt, devolver relatório. Nenhum chatbot simulado.
import React, { useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import useBrain from './useBrain'
import { useBrainUi, brainActions, clampWidth } from './brainStore'
import { openBrain, fmtChars, brainLinks, brainReport, brainReportSent, copyTextAsync } from './brainApi'
import BrainSettings from './BrainSettings'
import BrainImportModal from './BrainImportModal'
import BrainReportModal from './BrainReportModal'

export function useIsMobile() {
  const q = '(max-width: 820px)'
  const [m, setM] = useState(() => typeof window !== 'undefined' && window.matchMedia(q).matches)
  useEffect(() => {
    const mq = window.matchMedia(q); const h = () => setM(mq.matches)
    mq.addEventListener('change', h); return () => mq.removeEventListener('change', h)
  }, [])
  return m
}

const fp = (u) => { let h = 0; for (let i = 0; i < (u || '').length; i++) h = (h * 31 + u.charCodeAt(i)) | 0; return (h >>> 0).toString(16) }

function BrainBody({ b, ui, links }) {
  const { cfg, error, path, tab } = b
  const ready = cfg && cfg.enabled && cfg.url
  const [why, setWhy] = useState(false)
  const [quick, setQuick] = useState({ kind: '', text: '', busy: false })
  // Atalho de 1 clique: copia a última resposta completa da sessão e abre a conversa do Brain (mesmo gesto do clique).
  async function quickReport() {
    if (quick.busy || !b.tabKey) return
    setQuick({ kind: '', text: '', busy: true })
    const key = b.tabKey
    let got = ''
    const pr = brainReport(key, 'last').then(d => {
      if (!d.ok || !d.text) throw new Error(d.error || 'vazio')
      got = d.text; return d.text
    })
    pr.catch(() => {})
    if (cfg?.url) openBrain(cfg.url, cfg.open_pref, 'q')
    const r = await copyTextAsync(pr)
    if (!got) { setQuick({ kind: 'err', text: 'Esta sessão ainda não tem resposta do assistente para copiar.', busy: false }); return }
    if (!r.ok) { setQuick({ kind: 'err', text: 'O navegador não liberou a área de transferência. Use "Copiar relatório para Brain" e copie manualmente.', busy: false }); return }
    brainReportSent({ key, mode: 'last', text: got }).catch(() => {})
    setQuick({ kind: 'ok', text: `${fmtChars(got.length)} caracteres copiados. Cole na conversa do Brain (Ctrl+V / Cmd+V).`, busy: false })
  }
  if (!path) return <div className="brain-empty">Abra um projeto para usar o Brain.</div>
  if (error) return <div className="brain-empty brain-err" role="alert">{error}</div>
  if (!cfg) return <div className="brain-empty">Carregando…</div>
  const open = () => openBrain(cfg.url, cfg.open_pref, fp(cfg.url))
  return (
    <div className="brain-body" data-testid="brain-body">
      <div className="brain-proj">
        <div className="brain-proj-name"><Icon name="brain" /> {cfg.name || `${cfg.project_name} Brain`}</div>
        <div className="brain-proj-sub">Projeto: {cfg.project_name}</div>
      </div>
      {!ready && (
        <div className="brain-card" data-testid="brain-unset">
          <p>{cfg.configured ? 'O Brain deste projeto está desabilitado.' : 'Este projeto ainda não tem uma conversa do ChatGPT associada.'}</p>
          <button className="brain-btn brain-btn--primary" onClick={() => brainActions.modal('settings')} data-testid="brain-configure">
            <Icon name="settings" /> {cfg.configured ? 'Configurar Brain' : 'Associar conversa'}
          </button>
        </div>
      )}
      {ready && (
        <>
          <button className="brain-btn brain-btn--primary brain-btn--big" onClick={open} data-testid="brain-open">
            <Icon name="external" /> Abrir conversa do Brain
          </button>
          <a className="brain-link" href={cfg.url} target="_blank" rel="noopener noreferrer" data-testid="brain-open-link">
            Se nada abriu, use este link (nova aba)
          </a>
          <div className="brain-sect">Brain → Órbita</div>
          <div className="brain-row">
            <button className="brain-btn brain-btn--primary" onClick={() => brainActions.modal('import', { autoPaste: true })} data-testid="brain-paste-quick">
              <Icon name="copy" /> Colar prompt copiado do Brain
            </button>
            <button className="brain-btn" onClick={() => brainActions.modal('import')} data-testid="brain-import"><Icon name="download" /> Importar / Markdown</button>
          </div>
          <div className="brain-sect">Órbita → Brain</div>
          <div className="brain-row">
            <button className="brain-btn brain-btn--primary" onClick={quickReport} disabled={quick.busy || !b.tabKey} data-testid="brain-quick-report">
              <Icon name="upload" /> Copiar última resposta e abrir Brain
            </button>
            <button className="brain-btn" onMouseDown={e => e.preventDefault()}
              onClick={() => { brainActions.captureSelection(); brainActions.modal('report') }} data-testid="brain-report">
              <Icon name="scroll" /> Escolher trecho…
            </button>
          </div>
          {quick.text && (
            <div className={quick.kind === 'err' ? 'brain-warn' : 'brain-ok'} role="status" data-testid="brain-quick-msg">
              {quick.text}
              {quick.kind === 'ok' && <> A conversa não abriu? Pode ter sido bloqueio de pop-up — use o link acima.</>}
            </div>
          )}
        </>
      )}
      <div className="brain-row brain-row--end">
        <button className="brain-btn brain-btn--ghost" onClick={() => brainActions.modal('settings')} data-testid="brain-settings"><Icon name="settings" /> Configurar</button>
      </div>
      {links?.length > 0 && (
        <>
          <div className="brain-sect">Vínculos recentes</div>
          <ul className="brain-links" data-testid="brain-links">
            {links.slice(-5).reverse().map(l => (
              <li key={l.import_id || l.session_key + (l.report?.sent_at || '')}>
                <strong>{l.prompt_id || 'sem número'}</strong>
                {l.chars ? ` · ${fmtChars(l.chars)} car.` : ''}
                {l.report ? ` · relatório devolvido (${fmtChars(l.report.chars)})` : ' · aguardando relatório'}
              </li>
            ))}
          </ul>
        </>
      )}
      <button className="brain-why" onClick={() => setWhy(v => !v)} aria-expanded={why} data-testid="brain-why-btn">
        <Icon name="help" /> Por que a conversa não aparece aqui dentro?
      </button>
      {why && <p className="brain-why-text" data-testid="brain-why">{cfg.embed_reason} Autenticação, cookies e a conta continuam só no ChatGPT; o Órbita não os vê.</p>}
      {tab?.busy && <div className="brain-note">A sessão atual está trabalhando; prompts importados entram só quando você confirmar.</div>}
    </div>
  )
}

export default function BrainPanel() {
  const ui = useBrainUi()
  const b = useBrain()
  const mobile = useIsMobile()
  const [links, setLinks] = useState([])
  const drag = useRef(null)

  const path = b.path
  useEffect(() => {
    if (!ui.open || !path) { setLinks([]); return }
    let alive = true
    brainLinks(path).then(d => { if (alive && d.ok) setLinks(d.links || []) }).catch(() => {})
    return () => { alive = false }
  }, [ui.open, path, ui.modal, b.cfg?.url])

  // Se o projeto ativo muda com o painel de importação/relatório aberto, o modal se protege sozinho (ver modais).
  const modal = ui.modal && (
    ui.modal === 'settings' ? <BrainSettings b={b} onClose={() => brainActions.modal(null)} />
      : ui.modal === 'import' ? <BrainImportModal b={b} onClose={() => brainActions.modal(null)} />
        : ui.modal === 'report' ? <BrainReportModal b={b} onClose={() => brainActions.modal(null)} /> : null)

  const onDown = (e) => {
    e.preventDefault()
    const el = e.currentTarget.parentElement.parentElement
    drag.current = { x: e.clientX, w: ui.width, total: el.getBoundingClientRect().width + ui.width }
    const mv = (ev) => { const d = drag.current; if (d) brainActions.resize(clampWidth(d.w + (d.x - ev.clientX), d.total)) }
    const up = () => { drag.current = null; window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up) }
    window.addEventListener('pointermove', mv); window.addEventListener('pointerup', up)
  }
  const onKey = (e) => {
    if (e.key === 'ArrowLeft') brainActions.resize(clampWidth(ui.width + 24, 1600))
    if (e.key === 'ArrowRight') brainActions.resize(clampWidth(ui.width - 24, 1600))
  }

  const headerBtns = (
    <div className="brain-hdr-btns">
      {b.cfg?.enabled && b.cfg.url && (
        <button className="brain-ic" title="Abrir no navegador externo" aria-label="Abrir no navegador externo"
          onClick={() => window.open(b.cfg.url, '_blank', 'noopener,noreferrer')} data-testid="brain-external"><Icon name="external" /></button>
      )}
      {!mobile && <button className="brain-ic" title={ui.minimized ? 'Restaurar' : 'Minimizar'} aria-label="Minimizar" onClick={brainActions.minimize} data-testid="brain-min"><Icon name="chevron-down" /></button>}
      {!mobile && <button className="brain-ic" title={ui.maximized ? 'Restaurar tamanho' : 'Maximizar'} aria-label="Maximizar" onClick={brainActions.maximize} data-testid="brain-max"><Icon name="monitor" /></button>}
      <button className="brain-ic" title="Fechar Brain" aria-label="Fechar Brain" onClick={brainActions.close} data-testid="brain-close"><Icon name="x" /></button>
    </div>
  )

  if (!ui.open) return <>{modal}</>

  if (mobile) {
    return (
      <>
        <div className="brain-panel brain-panel--mobile" data-testid="brain-panel" role="dialog" aria-label="Brain">
          <div className="brain-seg" role="tablist">
            <button role="tab" aria-selected={ui.mobileView === 'session'} className={ui.mobileView === 'session' ? 'on' : ''}
              onClick={() => { brainActions.close() }} data-testid="brain-seg-session">Sessão</button>
            <button role="tab" aria-selected={ui.mobileView === 'brain'} className={ui.mobileView === 'brain' ? 'on' : ''} data-testid="brain-seg-brain">Brain</button>
            {headerBtns}
          </div>
          <BrainBody b={b} ui={ui} links={links} />
        </div>
        {modal}
      </>
    )
  }

  const style = ui.minimized ? undefined : ui.maximized ? { flex: '1 1 auto' } : { width: ui.width }
  return (
    <>
      <aside className={'brain-panel' + (ui.minimized ? ' brain-panel--min' : '') + (ui.maximized ? ' brain-panel--max' : '')}
        style={style} data-testid="brain-panel" aria-label="Brain">
        {!ui.minimized && !ui.maximized && (
          <div className="brain-resizer" role="separator" aria-orientation="vertical" tabIndex={0} aria-label="Redimensionar painel Brain"
            onPointerDown={onDown} onKeyDown={onKey} data-testid="brain-resizer"><span /></div>
        )}
        <div className="brain-hdr">
          <span className="brain-title"><Icon name="brain" /> {!ui.minimized && 'Brain'}</span>
          {headerBtns}
        </div>
        {!ui.minimized && <BrainBody b={b} ui={ui} links={links} />}
      </aside>
      {modal}
    </>
  )
}

/** Botão do cabeçalho do chat. Mostra se o projeto tem Brain (ponto) sem expor a URL. */
export function BrainButton({ compact }) {
  const ui = useBrainUi()
  return (
    <button className={'mode-chip shrink-0' + (compact ? '' : ' hdr-desktop-only')} onClick={brainActions.toggle}
      title={ui.open ? 'Fechar Brain' : 'Abrir Brain deste projeto'} aria-pressed={ui.open} data-testid="brain-button"
      style={{ fontSize: 13, padding: '2px 7px', opacity: ui.open ? 1 : 0.8,
        background: ui.open ? 'rgba(139,92,246,0.15)' : undefined, color: ui.open ? 'rgb(167 139 250)' : undefined }}>
      <Icon name="brain" /> <span className="brain-btn-label">Brain</span>
    </button>
  )
}
