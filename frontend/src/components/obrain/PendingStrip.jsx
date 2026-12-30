// P10.1.41 — faixa "Pendentes (N)" no topo da conversa. Atualiza pelos eventos que já existem (sem polling).
// "Executar" só abre o diálogo de confirmação: nada é enviado daqui.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost } from './obrainApi'
import { ExecuteDialog } from './PromptCard'
import { PromptDeleteDialog } from './PromptDelete'
import { useExecRuns, runsFor, loadRuns } from './execStore'
import { obrainSet } from './obrainStore'
import { splitPending } from './pendingState'

const LS = 'obrain_pending_collapsed'
const titleOf = (p) => p.title || p.objective

export default function PendingStrip({ project, onGoTo }) {
  const snap = useExecRuns()
  const [prompts, setPrompts] = useState([])
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem(LS) === '1' } catch { return false } })
  const [sheet, setSheet] = useState(null)      // {code, confirm?} | {archived: true}
  const [dlg, setDlg] = useState(null)
  const [del, setDel] = useState(null)          // código em exclusão (diálogo seguro do P10.1.33)
  const [err, setErr] = useState('')
  const seq = useRef(0)

  const load = useCallback(async () => {
    const id = ++seq.current
    const r = await oGet('prompts', { project, light: '1' }).catch(() => null)
    if (id === seq.current && r?.prompts) setPrompts(r.prompts)
  }, [project])
  useEffect(() => {
    load(); loadRuns(project)
    const f = (e) => { if (['run_start', 'run_end', 'reconnected'].includes((e.detail || {}).event)) load() }
    window.addEventListener('orbita-obrain', f)
    return () => window.removeEventListener('orbita-obrain', f)
  }, [load, project])

  const close = useCallback(() => { setSheet(null); setErr('') }, [])
  const closeDlg = useCallback(() => { setDlg(null); load() }, [load])
  useEffect(() => { const f = (e) => { if (e.key === 'Escape') close() }; window.addEventListener('keydown', f); return () => window.removeEventListener('keydown', f) }, [close])

  // sem as execuções carregadas, um prompt já executado pareceria pendente
  const ready = !!snap.byProject[snap.keyMap[project] || project]?.loaded
  const { pending, archived } = splitPending(prompts, runsFor(snap, project))

  const toggle = () => { const v = !collapsed; setCollapsed(v); try { localStorage.setItem(LS, v ? '1' : '0') } catch { /* sem storage */ } }
  const goTo = (code) => { close(); if (!onGoTo(code)) obrainSet({ tab: 'prompts', focusCode: code }) }
  const execute = async (code) => {
    const r = await oGet('prompts', { project, code }).catch(() => null)
    const p = r?.prompts?.[0]
    if (!p) { setErr(r?.error || 'Não foi possível abrir o prompt.'); return }
    close(); setDlg(p)
  }
  const setArchived = async (code, archived_) => {
    const r = await oPost('prompts/archive', { project, code, archived: archived_ })
    if (!r.ok) { setErr(r.error || 'Falhou.'); return }
    close(); load()
  }
  const cur = sheet?.code && prompts.find(p => p.code === sheet.code)

  return (
    <>
      {ready && (pending.length > 0 || archived.length > 0) && <div className="ob-pend" data-testid="ob-pend">
        <div className="ob-pend-head">
          {pending.length > 0
            ? <button type="button" onClick={toggle} aria-expanded={!collapsed} data-testid="ob-pend-toggle"><Icon name={collapsed ? 'chevron-down' : 'chevron-up'} size={14} /> Pendentes ({pending.length})</button>
            : <span />}
          {archived.length > 0 && <button type="button" onClick={() => setSheet({ archived: true })} data-testid="ob-pend-archived">Arquivados ({archived.length})</button>}
        </div>
        {pending.length > 0 && !collapsed && <div className="ob-pend-list" data-testid="ob-pend-list">
          {pending.map(({ prompt: p, failed }) => <button type="button" key={p.code} className="ob-pend-chip" onClick={() => setSheet({ code: p.code })} title={titleOf(p)} data-testid="ob-pend-chip" data-code={p.code}>
            <b>{p.code}</b><span>{titleOf(p)}</span>{failed && <em>falhou · reexecutar</em>}</button>)}
        </div>}
      </div>}
      {sheet && (cur || sheet.archived) && <div className="ob-modal" role="dialog" aria-modal="true" aria-label={cur ? `Ações de ${cur.code}` : 'Prompts arquivados'} onClick={e => { if (e.target === e.currentTarget) close() }} data-testid="ob-pend-sheet">
        <div className="ob-modalbox ob-pend-box">
          {cur ? <>
            <h3 className="ob-h">{cur.code} — {titleOf(cur)}</h3>
            {sheet.confirm ? <>
              <div className="st-row-desc">Arquivar tira o prompt da faixa. O texto e o histórico continuam guardados, e dá para restaurar em &ldquo;Arquivados&rdquo;.</div>
              <button type="button" className="confirm-btn ob-primary" onClick={() => setArchived(cur.code, true)} data-testid="ob-pend-confirm">Arquivar {cur.code}</button>
            </> : <>
              <button type="button" className="confirm-btn" onClick={() => goTo(cur.code)} data-testid="ob-pend-goto">Ir ao prompt</button>
              <button type="button" className="confirm-btn ob-primary" onClick={() => execute(cur.code)} data-testid="ob-pend-exec"><Icon name="play" /> Executar</button>
              <button type="button" className="confirm-btn" onClick={() => setSheet({ code: cur.code, confirm: true })} data-testid="ob-pend-archive">Arquivar</button>
              <button type="button" className="confirm-btn" onClick={() => { close(); setDel(cur.code) }} data-testid="ob-pend-delete">Excluir</button>
            </>}
          </> : <>
            <h3 className="ob-h">Arquivados ({archived.length})</h3>
            {archived.length === 0 && <div className="st-row-desc">Nenhum prompt arquivado.</div>}
            {archived.map(p => <div key={p.code} className="ob-pend-row"><span><b>{p.code}</b> {titleOf(p)}</span>
              <button type="button" className="confirm-btn" onClick={() => setArchived(p.code, false)} data-testid="ob-pend-restore" data-code={p.code}>Restaurar</button>
              <button type="button" className="confirm-btn" onClick={() => { close(); setDel(p.code) }} data-testid="ob-pend-delete" data-code={p.code}>Excluir</button></div>)}
          </>}
          {err && <div className="st-msg err" role="alert">{err}</div>}
          <button type="button" className="confirm-btn" onClick={close} data-testid="ob-pend-close">{sheet.confirm ? 'Cancelar' : 'Fechar'}</button>
        </div>
      </div>}
      {del && <PromptDeleteDialog project={project} code={del} onClose={() => setDel(null)} onDeleted={load} />}
      {dlg && <ExecuteDialog project={project} code={dlg.code} title={titleOf(dlg)} text={dlg.body} sourceMsg={dlg.source_msg} onClose={closeDlg} />}
    </>
  )
}
