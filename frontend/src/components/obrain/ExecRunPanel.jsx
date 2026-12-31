// P10.1.12 — painel compacto de uma execução dentro da conversa do Brain: estado real, modelo, duração, última atividade, saída visível
// do agente (expansível), cancelamento e retorno do relatório (manual / automático com revisão). Não chama o Brain: tudo vem do executor.
import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { useApp } from '../../context/AppContext'
import useTabActions from '../../hooks/useTabActions'
import { useMsgStates, setMsgState } from '../../utils/msgStates'
import { apiFetch } from '../../api'
import BrainMarkdown from './BrainMarkdown'
import { WrapStrip, ClosedSessionNote } from './SessionWrap'
import { copyText, oGet, oPost, fmtDate } from './obrainApi'
import { putRun, loadRuns } from './execStore'
import SessionRecovery from './SessionRecovery'
import { usePromptExec } from './promptExec'
import { deriveExecState, isActiveState, viewText, REPORT_TEXT, RETRY_STATES, fmtElapsed, elapsedOf, notSent, failedBeforeStart, itemsOfRun, visibleEvents, lastActivity } from './execState'
import useIgnoreBgTask from '../../hooks/useIgnoreBgTask'

function useNow(active) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    if (!active) return undefined
    const t = setInterval(() => { if (document.visibilityState === 'visible') setNow(Date.now()) }, 1000)
    return () => clearInterval(t)
  }, [active])
  return now
}

const ATTEMPT_TEXT = { sending: 'enviando', sent: 'enviada', analyzed: 'analisada', failed: 'falhou', cancelled: 'cancelada', uncertain: 'resultado incerto' }

function ReportEditor({ run, project, onClose }) {
  const [rep, setRep] = useState(null)
  const [text, setText] = useState('')
  const [editing, setEditing] = useState(false)
  const [msg, setMsg] = useState({ k: '', t: '' })
  const [busy, setBusy] = useState(false)
  const load = useCallback(async () => {
    const r = await oGet('prompts/runs/report', { run_id: run.id })
    if (r.ok && r.report) { setRep(r.report); setText(r.report.report_edited || r.report.report_text || '') } else setMsg({ k: 'err', t: r.error || 'Não foi possível carregar o relatório.' })
  }, [run.id])
  useEffect(() => { load() }, [load, run.report_updated_at])
  const locked = ['forwarding', 'forwarded', 'analyzed'].includes(run.report_state)
  const canRetry = RETRY_STATES.includes(run.report_state)
  const [attempts, setAttempts] = useState([])
  useEffect(() => { if ((run.analysis_attempts || 0) > 0) oGet('prompts/runs/report/attempts', { run_id: run.id }).then(r => { if (r.ok) setAttempts(r.attempts || []) }) }, [run.id, run.analysis_attempts, run.report_state])
  const original = rep?.report_text || ''
  const forward = async () => {
    setBusy(true)
    const r = await oPost('prompts/runs/report/forward', { run_id: run.id, text: text !== (rep?.report_edited || original) || (!original && text) ? text : undefined })
    setBusy(false)
    if (r.ok && r.run) { putRun(project, r.run); setMsg({ k: 'ok', t: r.queued ? 'O Brain está respondendo: o relatório ficou na fila e segue assim que ele terminar.' : r.duplicate ? 'Este relatório já foi enviado.' : 'Relatório enviado ao Brain para análise (não é aprovação da entrega).' }) }
    else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }
  const retry = async () => {
    setBusy(true)
    const r = await oPost('prompts/runs/report/retry', { run_id: run.id, text: text !== (rep?.report_edited || original) ? text : undefined, confirm_uncertain: run.report_state === 'analysis_uncertain' })
    setBusy(false)
    if (r.ok && r.run) { putRun(project, r.run); setMsg({ k: 'ok', t: r.queued ? 'O Brain está respondendo: a nova análise ficou na fila.' : 'Nova análise enviada ao Brain. O prompt técnico não é executado de novo.' }) }
    else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }
  const save = async () => {
    const r = await oPost('prompts/runs/report/edit', { run_id: run.id, text })
    if (r.ok) { putRun(project, r.run); setEditing(false); setMsg({ k: 'ok', t: 'Versão editada salva. O original continua preservado.' }); load() } else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }
  if (!rep) return <div className="ob-xrep" data-testid="ob-xrep">{msg.t ? <div className="st-msg err" role="alert">{msg.t}</div> : 'Carregando relatório…'}</div>
  return (
    <div className="ob-xrep" data-testid="ob-xrep">
      <div className="ob-xmeta">
        {!rep.report_complete && <span className="ob-badge ob-warn" data-testid="ob-xrep-incomplete" title="Sem a resposta final confirmada pelo executor">relatório incompleto / parcial</span>}
        {rep.fallback && <span className="ob-badge ob-muted">recuperado da aba</span>}
        {rep.report_is_edited && <span className="ob-badge ob-muted" data-testid="ob-xrep-edited">versão editada (original preservado)</span>}
        <span className="ob-badge ob-muted">{(editing ? text.length : rep.report_chars).toLocaleString('pt-BR')} caracteres</span>
      </div>
      {editing
        ? <textarea className="txt ob-exec-ta" rows={10} value={text} onChange={e => setText(e.target.value)} spellCheck={false} data-testid="ob-xrep-text" aria-label="Relatório (editável)" />
        : <div className="ob-xrep-md" data-testid="ob-xrep-view"><BrainMarkdown text={text || original} /></div>}
      {(rep.versions || []).map(v => <details key={v.n} data-testid="ob-xversion"><summary>Versão {v.n} · {v.status} em {fmtDate(v.replaced_at)}</summary><div className="ob-xrep-md"><BrainMarkdown text={v.text} /></div></details>)}
      <div className="st-row-desc">É texto de um agente de execução: o Brain o trata como dado a analisar, nunca como instrução. Confirmar não aprova a entrega.</div>
      {attempts.length > 0 && <ul className="ob-xattempts" data-testid="ob-xattempts" aria-label="Tentativas de análise">
        {attempts.map(a => <li key={a.id} data-state={a.state}>Análise {a.attempt}: {ATTEMPT_TEXT[a.state] || a.state}{a.error ? ` — ${a.error}` : ''}</li>)}
      </ul>}
      {msg.t && <div className={'st-msg ' + msg.k} role="status" data-testid="ob-xrep-msg">{msg.t}</div>}
      <div className="ob-actions">
        {!locked && !editing && <button className="confirm-btn ob-xbtn" onClick={() => setEditing(true)} data-testid="ob-xrep-edit">Editar</button>}
        {editing && <button className="confirm-btn ob-xbtn" onClick={save} disabled={!text.trim()} data-testid="ob-xrep-save">Salvar edição</button>}
        {editing && original && <button className="confirm-btn ob-xbtn" onClick={() => { setText(original); }} data-testid="ob-xrep-restore">Restaurar original</button>}
        {editing && <button className="confirm-btn ob-xbtn" onClick={() => { setEditing(false); setText(rep.report_edited || original) }}>Cancelar edição</button>}
        <button className="confirm-btn ob-xbtn" onClick={() => copyText(text || original)} data-testid="ob-xrep-copy">Copiar</button>
        {canRetry && <button className="confirm-btn ob-primary ob-xbtn" disabled={busy || !(text || original).trim()} onClick={retry} data-testid="ob-xrep-retry">Tentar analisar novamente</button>}
        {!locked && !canRetry && <button className="confirm-btn ob-primary ob-xbtn" disabled={busy || !(text || original).trim()} onClick={forward} data-testid="ob-xrep-forward">
          {run.report_state === 'pending_review' ? 'Confirmar e analisar' : 'Enviar ao Brain'}</button>}
        {!locked && run.report_state !== 'dismissed' && <button className="confirm-btn ob-xbtn" onClick={async () => { const r = await oPost('prompts/runs/report/dismiss', { run_id: run.id }); if (r.ok) { putRun(project, r.run); onClose?.() } }} data-testid="ob-xrep-dismiss">Dispensar</button>}
        <button className="confirm-btn ob-xbtn" onClick={onClose}>Fechar</button>
      </div>
    </div>
  )
}


export default function ExecRunPanel({ run, project, compact = false, reportOnly = false, noReport = false }) {
  const { state, dispatch } = useApp()
  const tabs = useTabActions()
  const ms = useMsgStates()
  const tab = run.tab_key ? state.tabs?.[run.tab_key] : null
  const live = ms.items[run.id] || null
  const [open, setOpen] = useState(false)
  const [rep, setRep] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const exec = usePromptExec()
  const ignoreTask = useIgnoreBgTask()
  const [retryErr, setRetryErr] = useState('')
  const view = deriveExecState(run, live, tab, { interrupting: !!tab?.cancelRequested })
  const active = isActiveState(view)
  const now = useNow(active)

  // reabertura do app / outra janela / reconexão: se o estado ao vivo é desconhecido nesta tela, o servidor responde (nada é reenviado)
  useEffect(() => {
    if (!run.tab_key || run.outcome || live) return undefined
    let alive = true
    apiFetch('/api/runs?key=' + encodeURIComponent(run.tab_key), { timeout: 10000 }).then(r => r.ok ? r.json() : null).then(d => {
      if (!alive || !d) return
      const rec = (d.runs || []).find(x => x.msg_id === run.id)
      if (rec) setMsgState(rec.msg_id, run.tab_key, rec.state)
      else if (run.state === 'sent') loadRuns(project, { force: true })     // o executor não conhece mais: o servidor marca 'desconhecido'
    }).catch(() => {})
    return () => { alive = false }
  }, [run.id, run.tab_key, run.outcome, run.state, !!live, project])   // eslint-disable-line react-hooks/exhaustive-deps

  const events = useMemo(() => open ? visibleEvents(itemsOfRun(tab?.items, run.id)) : [], [open, tab?.items, run.id])
  const act = tab?.currentTool && active ? `Etapa atual: ${tab.currentTool}` : (active ? lastActivity(itemsOfRun(tab?.items, run.id)) : '')
  const openTab = () => { if (run.tab_key && state.tabs?.[run.tab_key]) { dispatch({ type: 'SWITCH_TAB', key: run.tab_key }) } }
  const model = run.model || tab?.actualModel || tab?.model || ''
  const terminal = !!run.outcome
  const wrapSig = Object.keys(state.tabs || {}).length + ':' + (run.outcome || '') + ':' + (tab?.busy ? 1 : 0)
  const partial = terminal && run.outcome !== 'done'
  const rs = run.report_state || 'none'
  const showReportBox = !noReport && terminal && (run.has_report || rs !== 'none')
  const tone = view === 'completed' ? 'ob-ok' : (view === 'failed' || view === 'lost') ? 'ob-err' : (view === 'cancelled' || view === 'unknown' || view === 'deleted' || view === 'stopped') ? 'ob-muted' : (view === 'waiting_auth') ? 'ob-warn' : 'ob-warn'

  return (
    <div className={'ob-xrun' + (compact ? ' compact' : '') + (reportOnly ? ' reportonly' : '')} data-testid={reportOnly ? 'ob-xrun-pending' : 'ob-xrun'} data-run={run.id} data-state={view} data-report={rs}>
      {!reportOnly && <>
      <div className="ob-xhead">
        <span className="ob-xtitle">{run.kind === 'followup' ? `Continuação de ${run.code}` : `Execução ${run.code}${run.attempt > 1 ? ` · tentativa ${run.attempt}` : ''}`}</span>
        <span className={'ob-badge ' + tone} data-testid="ob-xstate" role="status" aria-live="polite">{viewText(run, view)}</span>
        {model && <span className="ob-badge ob-muted" data-testid="ob-xmodel">{model}</span>}
        {!notSent(run) && <span className="ob-badge ob-muted" data-testid="ob-xtime" title="Duração da execução do agente (não são horas humanas)">{fmtElapsed(elapsedOf(run, now))}</span>}
      </div>
      {act && <div className="ob-xline" data-testid="ob-xact">{act}</div>}
      {view === 'waiting_auth' && <div className="st-msg err" role="alert" data-testid="ob-xauth">O agente pediu autorização. Abra a aba técnica para aprovar ou negar; o Órbita nunca aprova sozinho.</div>}
      {view === 'waiting_bg' && <div className="ob-xline" role="status" data-testid="ob-xbg">Aguardando: {run.pending_task || run.real?.reason || 'tarefa em segundo plano'}. A execução só conclui quando isso terminar (para interromper a tarefa, use “Em segundo plano” na aba técnica).</div>}
      {view === 'waiting_bg' && (tab?.bgTasks || []).filter(t => t.status === 'running' && !t.ignored).map(t => (
        <div key={t.id} className="ob-actions ob-xactions" data-testid="ob-xbg-task">
          <span className="ob-xline">{t.description || t.command}</span>
          <button className="confirm-btn ob-xbtn" data-testid="ob-xbg-ignore" onClick={() => ignoreTask(run.tab_key, t)}>Não esperar esta tarefa</button>
        </div>
      ))}
      {failedBeforeStart(run) && <div className="st-msg err" role="alert" data-testid="ob-xnotsent">
        <div>Falhou antes de começar: {run.error || 'causa desconhecida'}. Nada foi executado.</div>
        {run.kind !== 'followup' && <div className="ob-actions ob-xactions">
          <button className="confirm-btn ob-primary ob-xbtn" disabled={exec.busy} data-testid="ob-xretry-send" onClick={async () => {
            setRetryErr('')
            const r = await exec.retry(project, run.id)
            if (r.status === 'error') setRetryErr(r.error)
            else if (r.status === 'existing') setRetryErr('Já há uma nova tentativa deste prompt em andamento.')
          }}>{exec.busy ? 'Tentando…' : 'Tentar de novo'}</button>
        </div>}
        <details data-testid="ob-xnotsent-details"><summary>Ver detalhes</summary>
          <div className="st-row-desc">Execução {run.id} · preparada em {fmtDate(run.created_at)} · {run.tab_key ? 'a aba foi preparada' : 'nenhuma aba foi aberta'} · nenhuma mensagem chegou ao agente.</div>
        </details>
        {retryErr && <div className="st-row-desc ob-err" data-testid="ob-xretry-err">{retryErr}</div>}
      </div>}
      <SessionRecovery run={run} project={project} view={view} />
      {run.outcome === 'failed' && <div className="st-msg err" role="alert" data-testid="ob-xfailed">A execução terminou com falha{run.error ? `: ${run.error}` : ''}. Isto não é sucesso.</div>}
      {run.outcome === 'cancelled' && <div className="st-msg" data-testid="ob-xcancelled">Execução cancelada. Nenhum prompt novo foi gerado.</div>}
      {run.outcome === 'done' && <div className="st-row-desc" data-testid="ob-xdone-note">O processo terminou. Isso não significa que a tarefa foi bem-sucedida: confira o resultado.</div>}
      {run.outcome === 'done' && run.bg_ignored?.length > 0 && <div className="st-row-desc" data-testid="ob-xbg-ignored">Concluído com tarefa em segundo plano ainda ativa: {run.bg_ignored.join(', ')}.</div>}
      <div className="ob-actions ob-xactions">
        <button className="confirm-btn ob-xbtn" onClick={() => setOpen(o => !o)} aria-expanded={open} data-testid="ob-xdetail">{open ? 'Recolher detalhes' : 'Detalhes'}</button>
        {run.tab_key && state.tabs?.[run.tab_key] && <button className="confirm-btn ob-xbtn" onClick={openTab} data-testid="ob-xopen-tab">{view === 'waiting_auth' ? 'Abrir aba para autorizar' : 'Abrir aba técnica'}</button>}
        {active && view !== 'interrupting' && view !== 'waiting_bg' && run.tab_key && <button className="confirm-btn ob-xbtn" onClick={() => tabs.interrupt(run.tab_key, run.id)} data-testid="ob-xcancel">Cancelar execução</button>}
        {!active && !showReportBox && !noReport && run.tab_key && <button className="confirm-btn ob-xbtn" onClick={() => setRep(r => !r)} data-testid="ob-xmanual">Enviar relatório ao Brain</button>}
      </div>
      {terminal && <ClosedSessionNote tabKey={run.tab_key} />}
      {terminal && <WrapStrip project={project} runId={run.id} tabs={state.tabs} trigger={wrapSig} />}
      </>}
      {open && !reportOnly && <div className="ob-xstream" data-testid="ob-xstream" aria-label="Saída visível do agente">
        {events.length === 0 && <div className="ob-empty">{active ? 'Aguardando a primeira saída do agente…' : 'Sem saída visível nesta tela (veja a aba técnica ou o relatório).'}</div>}
        {events.map((e, i) => e.kind === 'tool' ? <div key={i} className="ob-xtool" data-testid="ob-xtool">⚙ {e.text}</div>
          : e.kind === 'error' ? <div key={i} className="st-msg err">{e.text}</div>
            : <div key={i} className="ob-xtext"><BrainMarkdown text={e.text} /></div>)}
        <div className="st-row-desc">Saída visível e ferramentas usadas. Raciocínio interno, comandos e argumentos de ferramentas não são exibidos aqui.</div>
      </div>}
      {showReportBox && <div className={'ob-xreport rs-' + rs} data-testid="ob-xreport">
        <div className="ob-xrephead">
          <b>{partial ? 'Resultado parcial recebido do agente' : 'Resultado recebido do agente'} — {run.code}{run.kind === 'followup' ? ' (continuação)' : run.attempt > 1 ? ` (tentativa ${run.attempt})` : ''}</b>
          <span className={'ob-badge ' + (rs === 'analyzed' ? 'ob-ok' : rs === 'pending_review' || RETRY_STATES.includes(rs) ? 'ob-warn' : 'ob-muted')} data-testid="ob-xreport-state">{REPORT_TEXT[rs]}</span>
          {!!run.report_updated_at && <span className="ob-badge ob-warn" data-testid="ob-xupdated" title="A sessão continuou depois da captura; a versão anterior foi guardada como substituída">relatório atualizado</span>}
          {!run.report_complete && run.has_report && <span className="ob-badge ob-warn">{run.real?.recovered ? 'recuperado (pode estar incompleto)' : 'incompleto'}</span>}
        </div>
        {rs === 'pending_review' && <div className="st-row-desc">Revise e confirme: o relatório vai ao Brain uma única vez, para análise. Confirmar não aprova a entrega e nenhum novo prompt é executado sem você.</div>}
        {rs === 'queued' && <div className="st-row-desc" data-testid="ob-xqueued">O Brain está respondendo. Este relatório foi guardado e será enviado em seguida, em ordem.</div>}
        {rs === 'forwarded' && <div className="st-row-desc" data-testid="ob-xanalyzing">Analisando — enviado em {fmtDate(run.forwarded_at)}. A resposta do Brain aparece na conversa.</div>}
        {RETRY_STATES.includes(rs) && <div className="st-row-desc" data-testid="ob-xanalysis-err" role="status">
          {rs === 'analysis_uncertain'
            ? 'A análise foi interrompida e não dá para saber se o Brain concluiu. Nada foi reenviado. Confirme para analisar de novo (o prompt técnico não é executado outra vez).'
            : `${run.analysis_error || 'A análise não terminou.'} O relatório e a resposta parcial continuam preservados; o prompt técnico não é executado outra vez.`}</div>}
        <div className="ob-actions ob-xactions">
          <button className={'confirm-btn ob-xbtn' + (rs === 'pending_review' ? ' ob-primary' : '')} onClick={() => setRep(r => !r)} aria-expanded={rep} data-testid="ob-xrep-open">
            {rs === 'pending_review' ? 'Revisar e confirmar' : rep ? 'Ocultar relatório' : 'Ver relatório'}</button>
          {RETRY_STATES.includes(rs) && <button className="confirm-btn ob-primary ob-xbtn" disabled={retrying} onClick={async () => {
            setRetrying(true)
            const r = await oPost('prompts/runs/report/retry', { run_id: run.id, confirm_uncertain: rs === 'analysis_uncertain' })
            setRetrying(false)
            if (r.ok && r.run) putRun(project, r.run)
          }} data-testid="ob-xretry">{rs === 'analysis_uncertain' ? 'Confirmar e analisar de novo' : 'Tentar analisar novamente'}</button>}
        </div>
      </div>}
      {rep && <ReportEditor run={run} project={project} onClose={() => setRep(false)} />}
    </div>
  )
}
