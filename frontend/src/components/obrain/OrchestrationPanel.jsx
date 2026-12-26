// P10.1.20.1 — orquestração dos agentes DENTRO da central de prompts (não é uma segunda central): inventário real, perguntas dos agentes com
// decisão proposta (responder / perguntar ao usuário / aguardar dependência), dependências, encerramento com evidência e paralelo sugerido.
// O servidor revalida todo alvo; aqui só se mostra e se aciona. Conteúdo vindo dos agentes é exibido como TEXTO (nunca como instrução).
import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import { oGet, oPost } from './obrainApi'
import { putRun } from './execStore'
import { sendWithRetry } from './promptExec'
import { TabStateLabel } from './SessionWrap'
import { ACTION_TEXT, LIFE_LABEL, DEP_TEXT, autoCandidates, closeCandidates, groupDecisions, attentionCount } from './orchState'

const sleep = (ms) => new Promise(r => setTimeout(r, ms))

export default function OrchestrationPanel({ project, onChanged }) {
  const { state } = useApp()
  const [inv, setInv] = useState(null)
  const [par, setPar] = useState(null)
  const [open, setOpen] = useState(false)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState('')
  const [drafts, setDrafts] = useState({})
  const done = useRef(new Set())          // decisões automáticas já disparadas por esta janela (o servidor também deduplica)
  const lock = useRef(false)

  const load = useCallback(async () => {
    const r = await oGet('orchestration', { project })
    if (r.ok) { setInv(r); setErr('') } else setErr(r.error || 'Não foi possível carregar o inventário.')
    const p = await oGet('orchestration/parallel', { project })
    if (p.ok) setPar(p)
  }, [project])

  useEffect(() => { setInv(null); load(); const t = setInterval(() => { if (document.visibilityState === 'visible') load() }, 15000); return () => clearInterval(t) }, [load])

  // enviar a continuação já PREPARADA (mesma aba e sessão; reabre a aba fechada na mesma sessão). Nada é enviado se a aba/sessão não conferir.
  const sendPrepared = useCallback(async (fu) => {
    const key = fu.tab_key
    if (!state.tabs?.[key]) {
      const x = await api('/api/closed/reopen', { key }, { timeout: 45000, noRetry: true }).then(async rr => ({ ok: rr.ok, ...(await rr.json().catch(() => ({}))) })).catch(() => ({ ok: false }))
      if (!x.ok || x.error) throw new Error(`Não foi possível reabrir a aba${x.error ? ` (${x.error})` : ''}; nada foi enviado.`)
    }
    let o = await oPost('prompts/exec/opened', { run_id: fu.id, tab_key: key })
    for (let i = 0; i < 30 && !o.ok && o.code === 'tab_not_ready'; i++) { await sleep(500); o = await oPost('prompts/exec/opened', { run_id: fu.id, tab_key: key }) }
    if (!o.ok) { await oPost('prompts/exec/fail', { run_id: fu.id, state: 'failed', error: o.error || '' }); throw new Error(o.error || 'A aba de destino não confere; nada foi enviado.') }
    const s = await sendWithRetry(key, fu.text, fu.id)
    if (!s.ok) { await oPost('prompts/exec/fail', { run_id: fu.id, state: 'failed', error: s.error || '' }); throw new Error(s.error || 'O Órbita não confirmou o recebimento.') }
    const d = await oPost('prompts/exec/sent', { run_id: fu.id, msg_id: s.msg_id })
    if (d.run) putRun(project, d.run)
  }, [state.tabs, project])

  const act = useCallback(async (label, fn) => {
    if (lock.current) return
    lock.current = true; setBusy(label); setErr('')
    try { await fn() } catch (e) { setErr(e.message || 'Falhou.') } finally { lock.current = false; setBusy(''); await load(); onChanged && onChanged() }
  }, [load, onChanged])

  const decide = (q) => act('decide', async () => { const r = await oPost('orchestration/decide', { project, question_id: q.id }); if (!r.ok) throw new Error(r.error) })
  const apply = (d, text, auto = false) => act('apply', async () => {
    const r = await oPost('orchestration/apply', { project, decision_id: d.id, text: text || undefined, auto })
    if (!r.ok) throw new Error(r.error || 'Recusado pelo servidor.')
    if (r.decision?.followup) { putRun(project, r.decision.followup); await sendPrepared(r.decision.followup) }
  })
  const dismiss = (d) => act('dismiss', async () => { const r = await oPost('orchestration/dismiss', { project, decision_id: d.id }); if (!r.ok) throw new Error(r.error) })
  const cfgSet = (patch, minutes) => act('cfg', async () => { const r = await oPost('orchestration/config', { project, cfg: patch, authorize_minutes: minutes }); if (!r.ok) throw new Error(r.error) })
  const dep = (code, on, status, remove) => act('dep', async () => { const r = await oPost('orchestration/dep', { project, code, on, status, remove }); if (!r.ok) throw new Error(r.error) })
  const validate = (code, value) => act('validate', async () => { const r = await oPost('orchestration/validate', { project, code, value }); if (!r.ok) throw new Error(r.error) })
  const close = (code, auto = false) => act('close', async () => { const r = await oPost('orchestration/close', { project, code, auto }); if (!r.ok) throw new Error(r.error + (r.missing ? ` (${r.missing.join('; ')})` : '')) })
  const authPar = (codes) => act('par', async () => { const r = await oPost('orchestration/parallel/authorize', { project, codes }); if (!r.ok) throw new Error(r.error) })

  // modo automático: SOMENTE com opção ligada + autorização vigente + não pausado (autoCandidates); cada decisão dispara no máximo uma vez
  useEffect(() => {
    if (!inv || lock.current) return
    const dec = inv.decisions || []
    for (const q of (inv.questions || [])) if (!q.answered && !groupDecisions(inv)[q.id] && inv.cfg.auto_answer && inv.cfg.auth_active && !inv.cfg.paused && !done.current.has('q' + q.id)) { done.current.add('q' + q.id); decide(q); return }
    const c = autoCandidates(inv, dec).find(d => !done.current.has(d.id))
    if (c) { done.current.add(c.id); apply(c, null, true); return }
    const k = closeCandidates(inv).find(i => !done.current.has('c' + i.run.id))
    if (k) { done.current.add('c' + k.run.id); close(k.code, true) }
  }, [inv]) // eslint-disable-line react-hooks/exhaustive-deps

  if (project === 'global') return null
  const n = attentionCount(inv)
  const dec = groupDecisions(inv)
  const cfg = inv?.cfg || {}
  return (
    <section className="ob-orch" data-testid="ob-orch" aria-label="Orquestração dos agentes">
      <button type="button" className="confirm-btn ob-orch-toggle" aria-expanded={open} onClick={() => setOpen(!open)} data-testid="ob-orch-toggle">
        Orquestração dos agentes {n > 0 && <b data-testid="ob-orch-count">{n} precisa(m) de você</b>}{cfg.paused ? ' · automação pausada' : ''}
      </button>
      {err && <div className="st-msg err" role="alert" data-testid="ob-orch-err">{err}</div>}
      {open && inv && <div className="ob-orch-body">
        <div className="ob-orch-cfg" data-testid="ob-orch-cfg">
          <label><input type="checkbox" checked={!!cfg.auto_answer} onChange={e => cfgSet({ auto_answer: e.target.checked })} data-testid="ob-orch-auto-answer" /> Responder automaticamente perguntas técnicas rotineiras</label>
          <label><input type="checkbox" checked={!!cfg.auto_close} onChange={e => cfgSet({ auto_close: e.target.checked })} data-testid="ob-orch-auto-close" /> Encerrar automaticamente com evidência de conclusão</label>
          <div className="ob-actions">
            <button className="confirm-btn" onClick={() => cfgSet({}, 60)} data-testid="ob-orch-authorize">Autorizar automático por 1 h{cfg.auth_active ? ' (vigente)' : ''}</button>
            {cfg.auth_active && <button className="confirm-btn" onClick={() => cfgSet({}, 0)} data-testid="ob-orch-revoke">Revogar autorização</button>}
            <button className="confirm-btn" onClick={() => cfgSet({ paused: !cfg.paused })} data-testid="ob-orch-pause">{cfg.paused ? 'Retomar automação' : 'Pausar automação / assumir controle'}</button>
          </div>
          <div className="st-row-desc">Padrão: manual. Nunca automático: custos, dados reais, deploy, merge, operações destrutivas, escopo ou permissões. Limitação: o modo automático só age enquanto este painel estiver aberto no app; não há automação em segundo plano.</div>
        </div>
        {inv.cycle && <div className="st-msg err" role="alert" data-testid="ob-orch-cycle">Dependência circular: {inv.cycle.join(' → ')}</div>}
        <h4 className="ob-h">Perguntas dos agentes</h4>
        {(inv.questions || []).filter(q => !q.answered).length === 0 && <div className="ob-empty" data-testid="ob-orch-noq">Nenhuma pergunta pendente.</div>}
        {(inv.questions || []).filter(q => !q.answered).map(q => {
          const d = dec[q.id]
          const text = drafts[q.id] ?? d?.proposed ?? ''
          return (
            <div key={q.id} className="ob-pcard ob-orch-q" data-testid="ob-orch-q" data-code={q.code} data-action={d?.action || ''} data-status={d?.status || ''}>
              <div className="ob-pcard-head"><b>{q.code}</b> <span className="st-row-desc">tentativa {q.attempt} · sessão {q.claude_session_id ? String(q.claude_session_id).slice(0, 8) : '—'} ·{' '}{q.tab?.state === 'closed' ? 'sessão encerrada' : q.tab?.state === 'open' ? 'aba aberta' : 'aba sem registro'}</span></div>
              <pre className="ob-pcard-body" data-testid="ob-orch-qtext">{q.text}</pre>
              {!d && <div className="ob-actions"><button className="confirm-btn" disabled={!!busy} onClick={() => decide(q)} data-testid="ob-orch-decide">Classificar</button></div>}
              {d && <>
                <div className="st-row-desc" data-testid="ob-orch-reason"><b>{ACTION_TEXT[d.action]}</b> — {d.reason}{d.risk?.length ? ` (temas sensíveis: ${d.risk.join(', ')})` : ''}</div>
                {d.status === 'waiting' && <div className="st-row-desc" data-testid="ob-orch-waiting">Aguardando dependência; nada será enviado.</div>}
                <textarea className="txt" rows={3} value={text} placeholder="Resposta ao agente (você decide o texto)" onChange={e => setDrafts({ ...drafts, [q.id]: e.target.value })} data-testid="ob-orch-text" />
                <div className="ob-actions">
                  <button className="confirm-btn ob-primary" disabled={!!busy || !text.trim() || d.stale} onClick={() => apply(d, text)} data-testid="ob-orch-send">Enviar à mesma sessão</button>
                  <button className="confirm-btn" disabled={!!busy} onClick={() => dismiss(d)} data-testid="ob-orch-dismiss">Assumir (não responder agora)</button>
                </div>
              </>}
            </div>)
        })}
        <h4 className="ob-h">Inventário ({inv.total})</h4>
        <ul className="ob-orch-inv" data-testid="ob-orch-inv">
          {inv.items.map(i => (
            <li key={i.code} data-testid="ob-orch-item" data-code={i.code} data-life={i.life}>
              <b>{i.code}</b> {i.objective} — <span data-testid="ob-orch-state">{i.real?.label || LIFE_LABEL[i.life] || i.life}</span>
              {i.real && !['completed', 'prepared'].includes(i.real.state) && i.real.reason && <span className="st-row-desc" data-testid="ob-orch-reason"> · {i.real.reason}</span>}
              {i.real?.state === 'completed' && i.real.tab === 'closed' && <TabStateLabel tab={i.tab} tabKey={i.run?.tab_key} />}
              {!i.real && <TabStateLabel tab={i.tab} tabKey={i.run?.tab_key} />}
              {i.wait_reason && <span className="ob-warn" data-testid="ob-orch-wait"> · {i.wait_reason}</span>}
              {i.deps.map(d => <span key={d.on} className="st-row-desc" data-testid="ob-orch-dep"> · {d.on}: {DEP_TEXT[d.status]}{d.met ? ', validada' : ', pendente'}
                {d.status === 'hypothesis' && <button className="confirm-btn ob-xbtn" onClick={() => dep(i.code, d.on, 'confirmed')} data-testid="ob-orch-dep-confirm">Confirmar</button>}</span>)}
              {i.life === 'done' && i.run && !i.run.closed && <>
                <button className="confirm-btn ob-xbtn" onClick={() => validate(i.code, true)} data-testid="ob-orch-validate">Validar resultado</button>
                <button className="confirm-btn ob-xbtn" onClick={() => close(i.code)} data-testid="ob-orch-close">Encerrar (se houver evidência)</button></>}
            </li>))}
        </ul>
        <h4 className="ob-h">Decisões recentes</h4>
        <ul data-testid="ob-orch-decisions">{(inv.decisions || []).slice(0, 8).map(d => <li key={d.id} className="st-row-desc" data-status={d.status}>{d.code} · {ACTION_TEXT[d.action]} · {d.status}{d.actor ? ` (${d.actor === 'auto' ? 'automático' : 'usuário'})` : ''}{d.stale ? ' · desatualizada' : ''}</li>)}</ul>
        {par?.pairs?.length > 0 && <>
          <h4 className="ob-h">Paralelo sugerido</h4>
          {par.pairs.map(p => <div key={p.codes.join('+')} className="st-row-desc" data-testid="ob-orch-par">{p.codes.join(' + ')}: {p.note}
            <button className="confirm-btn ob-xbtn" onClick={() => authPar(p.codes)} data-testid="ob-orch-par-auth">Autorizar sugestão (não inicia)</button></div>)}
        </>}
      </div>}
    </section>
  )
}
