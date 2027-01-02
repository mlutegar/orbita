// P10.1.41 — faixa "Pendentes (N)" no topo da conversa. Atualiza pelos eventos que já existem (sem polling).
// "Executar" só abre o diálogo de confirmação: nada é enviado daqui.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { publishPrompts, publishFuCount, focusPending, usePendingCounts } from './pendingCountStore'
import { oGet, oPost } from './obrainApi'
import { ExecuteDialog } from './PromptCard'
import { PromptDeleteDialog } from './PromptDelete'
import { useExecRuns, runsFor, loadRuns } from './execStore'
import { obrainSet } from './obrainStore'
import { splitPending, splitFollowups } from './pendingState'
import { useFollowups, setDismissed, loadDismissed } from './followupStore'

const LS = 'obrain_pending_collapsed'
const NOT_LOADED = []
const titleOf = (p) => p.title || p.objective

export default function PendingStrip({ project, onGoTo, onGoToCard }) {
  const snap = useExecRuns()
  const fuSnap = useFollowups()
  const [prompts, setPrompts] = useState(NOT_LOADED)
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem(LS) === '1' } catch { return false } })
  const [sheet, setSheet] = useState(null)      // {code, confirm?} | {fu: origem, confirm?} | {archived: true}
  const [dlg, setDlg] = useState(null)
  const [del, setDel] = useState(null)          // código em exclusão (diálogo seguro do P10.1.33)
  const [err, setErr] = useState('')
  const seq = useRef(0)

  const load = useCallback(async () => {
    const id = ++seq.current
    loadDismissed(project)
    const r = await oGet('prompts', { project, light: '1' }).catch(() => null)
    if (id === seq.current && r?.prompts) setPrompts(r.prompts)
  }, [project])
  useEffect(() => {
    load(); loadRuns(project)
    const f = (e) => { if (['run_start', 'run_end', 'reconnected', 'followup_dismissed'].includes((e.detail || {}).event)) load() }
    window.addEventListener('orbita-obrain', f)
    return () => window.removeEventListener('orbita-obrain', f)
  }, [load, project])

  const close = useCallback(() => { setSheet(null); setErr('') }, [])
  const closeDlg = useCallback(() => { setDlg(null); load() }, [load])
  useEffect(() => { const f = (e) => { if (e.key === 'Escape') close() }; window.addEventListener('keydown', f); return () => window.removeEventListener('keydown', f) }, [close])

  // sem as execuções carregadas, um prompt já executado pareceria pendente
  const ready = !!snap.byProject[snap.keyMap[project] || project]?.loaded
  const split = splitPending(prompts, runsFor(snap, project))
  const pending = ready ? split.pending : [], archived = ready ? split.archived : []
  const fus = splitFollowups(fuSnap.entries.values(), fuSnap.dismissed, project)
  const total = pending.length + fus.pending.length
  const totalArchived = archived.length + fus.archived.length
  // P10.1.53: contagem para o cabeçalho/lista; tocar nela abre a faixa e a mostra
  const box = useRef(null)
  const { focus } = usePendingCounts()
  useEffect(() => { if (prompts !== NOT_LOADED) publishPrompts(project, prompts) }, [project, prompts])
  useEffect(() => { publishFuCount(project, fus.pending.length) }, [project, fus.pending.length])
  useEffect(() => {
    if (focus !== project || !total) return
    setCollapsed(false); box.current?.scrollIntoView({ block: 'nearest' }); box.current?.querySelector('[data-testid=ob-pend-toggle]')?.focus()
    focusPending('')
  }, [focus, project, total])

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
  const dismiss = async (key, on) => {
    const r = await setDismissed(project, key, on)
    if (r.ok) close(); else setErr(r.error)
  }
  const cur = sheet?.code && prompts.find(p => p.code === sheet.code)
  const fu = sheet?.fu && fus.pending.find(e => e.key === sheet.fu)
  const goToCard = (key) => { close(); onGoToCard(key) }
  const sendFu = () => { goToCard(fu.key); fu.send() }      // o andamento e os erros aparecem no próprio cartão

  return (
    <>
      {(total > 0 || totalArchived > 0) && <div className="ob-pend" ref={box} data-testid="ob-pend">
        <div className="ob-pend-head">
          {total > 0
            ? <button type="button" onClick={toggle} aria-expanded={!collapsed} data-testid="ob-pend-toggle"><Icon name={collapsed ? 'chevron-down' : 'chevron-up'} size={14} /> Pendentes ({total})</button>
            : <span />}
          {totalArchived > 0 && <button type="button" onClick={() => setSheet({ archived: true })} data-testid="ob-pend-archived">Arquivados ({totalArchived})</button>}
        </div>
        {total > 0 && !collapsed && <div className="ob-pend-list" data-testid="ob-pend-list">
          {pending.map(({ prompt: p, failed }) => <button type="button" key={p.code} className="ob-pend-chip" onClick={() => setSheet({ code: p.code })} title={titleOf(p)} data-testid="ob-pend-chip" data-code={p.code}>
            <b>{p.code}</b><span>{titleOf(p)}</span>{failed && <em>falhou · reexecutar</em>}</button>)}
          {fus.pending.map(e => <button type="button" key={e.key} className="ob-pend-chip ob-pend-fu" onClick={() => setSheet({ fu: e.key })} title={e.text} data-testid="ob-pend-fu" data-code={e.code}>
            <b>↪ {e.code}</b><span>continuação</span>{e.failed && <em>falhou</em>}</button>)}
        </div>}
      </div>}
      {sheet && (cur || sheet.archived) && <div className="ob-modal" role="dialog" aria-modal="true" aria-label={cur ? `Ações de ${cur.code}` : 'Arquivados'} onClick={e => { if (e.target === e.currentTarget) close() }} data-testid="ob-pend-sheet">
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
            <h3 className="ob-h">Arquivados ({totalArchived})</h3>
            {totalArchived === 0 && <div className="st-row-desc">Nada arquivado.</div>}
            {fus.archived.map(e => <div key={e.key} className="ob-pend-row"><span><b>↪ {e.code}</b> continuação</span>
              <button type="button" className="confirm-btn" onClick={() => dismiss(e.key, false)} data-testid="ob-pend-fu-restore">Restaurar</button></div>)}
            {archived.map(p => <div key={p.code} className="ob-pend-row"><span><b>{p.code}</b> {titleOf(p)}</span>
              <button type="button" className="confirm-btn" onClick={() => setArchived(p.code, false)} data-testid="ob-pend-restore" data-code={p.code}>Restaurar</button>
              <button type="button" className="confirm-btn" onClick={() => { close(); setDel(p.code) }} data-testid="ob-pend-delete" data-code={p.code}>Excluir</button></div>)}
          </>}
          {err && <div className="st-msg err" role="alert">{err}</div>}
          <button type="button" className="confirm-btn" onClick={close} data-testid="ob-pend-close">{sheet.confirm ? 'Cancelar' : 'Fechar'}</button>
        </div>
      </div>}
      {fu && <div className="ob-modal" role="dialog" aria-modal="true" aria-label={`Continuação para ${fu.code}`} onClick={e => { if (e.target === e.currentTarget) close() }} data-testid="ob-pend-fu-sheet">
        <div className="ob-modalbox ob-pend-box">
          <h3 className="ob-h">↪ {fu.code} · continuação</h3>
          {sheet.confirm ? <>
            <div className="st-row-desc">Enviar esta instrução para a aba técnica {fu.code}?</div>
            <pre className="ob-pcard-body">{fu.text}</pre>
            {fu.sessionClosed && <div className="st-msg" role="status">A sessão está encerrada: a mesma sessão é reaberta e a instrução é entregue.</div>}
            {fu.tabBusy && <div className="st-msg" role="status">A aba está executando: a instrução entra na fila dela; nada é interrompido.</div>}
            <button type="button" className="confirm-btn ob-primary" onClick={sendFu} data-testid="ob-pend-fu-confirm"><Icon name="play" /> {fu.sessionClosed ? 'Reabrir aba e enviar' : fu.tabBusy ? 'Enviar mesmo assim (entra na fila)' : 'Enviar para aba'}</button>
          </> : <>
            <button type="button" className="confirm-btn" onClick={() => goToCard(fu.key)} data-testid="ob-pend-fu-goto">Ir ao cartão</button>
            <button type="button" className="confirm-btn ob-primary" onClick={() => setSheet({ fu: fu.key, confirm: true })} data-testid="ob-pend-fu-send"><Icon name="play" /> {fu.sessionClosed ? 'Reabrir aba e enviar' : 'Enviar'}</button>
            <button type="button" className="confirm-btn" onClick={() => dismiss(fu.key, true)} data-testid="ob-pend-fu-dismiss">Dispensar</button>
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
