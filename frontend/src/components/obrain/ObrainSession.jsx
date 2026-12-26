// P10.1.1 — aba "Sessão": sessão interna do Claude, checkpoints de recuperação e diretrizes permanentes (global + projeto).
import React, { useCallback, useEffect, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, fmtDate } from './obrainApi'
import { RestartSessionBox } from './SessionRestart'

const CK_STATUS = { proposed: 'proposto (não validado)', validated: 'validado', rejected: 'rejeitado' }
const CK_KIND = { summary: 'resumo do Brain', claude_compact: 'compactação do Claude' }

export default function ObrainSession({ project, onSaved }) {
  const [conv, setConv] = useState(null)
  const [info, setInfo] = useState(null)
  const [cks, setCks] = useState([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const [edit, setEdit] = useState({})
  const [ins, setIns] = useState({ global: '', project: '' })
  const [insOrig, setInsOrig] = useState({ global: '', project: '' })

  const load = useCallback(async () => {
    const c = await oGet('conversation', { project })
    if (!c.ok) { setMsg({ kind: 'err', text: c.error || 'Falha ao abrir.' }); return }
    setConv(c.conversation)
    const r = await oGet('checkpoints', { conv: c.conversation.id })
    setCks(r.checkpoints || []); setInfo(r.session || c.session)
    const i = await oGet('instructions')
    const v = { global: i.global || '', project: project === 'global' ? '' : (i.projects?.[Object.keys(i.projects || {}).find(k => k === project || k.toLowerCase() === project.toLowerCase())] || '') }
    setIns(v); setInsOrig(v)
  }, [project])
  useEffect(() => { load() }, [load])
  useEffect(() => {
    const f = (e) => { const m = e.detail || {}; if (['session', 'checkpoint', 'run_end', 'reconnected'].includes(m.event)) load() }
    window.addEventListener('orbita-obrain', f); return () => window.removeEventListener('orbita-obrain', f)
  }, [load])

  const act = async (fn, ok) => {
    setBusy(true); setMsg(null)
    const r = await fn(); setBusy(false)
    if (!r.ok) setMsg({ kind: 'err', text: r.error || 'Falhou.' }); else { if (ok) setMsg({ kind: 'ok', text: ok }); await load(); onSaved?.() }
  }
  const create = () => act(() => oPost('checkpoints', { conv_id: conv.id }, 200000), 'Checkpoint proposto. Revise antes de validar — o resumo do modelo não é fato confirmado.')
  const setStatus = (c, status) => act(() => oPost('checkpoints/update', { conv_id: conv.id, id: c.id, status, text: edit[c.id] ?? undefined }))
  const publish = (c) => { if (window.confirm('Publicar este checkpoint na base de conhecimento (arquivo Markdown local, sem commit)?')) act(() => oPost('checkpoints/publish', { conv_id: conv.id, id: c.id }), 'Publicado na base (ainda sem commit/push).') }
  const saveIns = (scope) => act(() => oPost('instructions', { scope, text: scope === 'global' ? ins.global : ins.project, project }), 'Diretrizes salvas.')

  const a = info?.active
  return (
    <div className="ob-session" data-testid="ob-session">
      <section className="ob-card">
        <h3>Sessão interna do Claude</h3>
        <p className="st-row-desc">A conversa que você vê é <b>uma só e permanente</b>: o histórico fica neste computador (SQLite). A sessão do Claude Code é só o motor
          interno; se ela se perder, o Órbita cria outra e restaura o contexto (memória, checkpoints, mensagens recentes e conhecimento do projeto) — sem criar conversa nova.</p>
        {info ? <ul className="ob-list" data-testid="ob-session-info">
          <li>Sessão ativa: {a ? <><code>{a.claude_session_id.slice(0, 8)}…</code> · {a.turns} turno(s) · contexto ≈ {a.ctx_tokens} tokens</> : 'nenhuma (será criada no próximo envio)'}</li>
          <li>Sessões anteriores nesta conversa: {info.sessions}{info.lost ? ` (${info.lost} perdida(s) e recuperada(s))` : ''}</li>
          <li>Checkpoints: {info.checkpoints}{info.needs_checkpoint ? ' — recomendado criar um agora' : ''}</li></ul> : <div className="st-row-desc">Carregando…</div>}
        {conv && <>
          <h4 className="ob-h4">Reiniciar sessão do Brain</h4>
          <p className="st-row-desc">Use se o Brain começar a falhar com erro interno. Nada é apagado: o histórico, os relatórios, os anexos e a memória ficam como estão e o contexto é reconstruído a partir deles.</p>
          <RestartSessionBox conv={conv} session={info} onDone={load} />
          {info?.previous?.length > 0 && <ul className="ob-list" data-testid="ob-session-previous">
            {info.previous.map(p => <li key={p.id}>Sessão anterior <code>{(p.claude_session_id || '').slice(0, 8)}…</code> · {{ restarted: 'reiniciada por você', lost: 'perdida e recuperada', retired: 'substituída' }[p.status] || p.status} · {p.turns} turno(s){p.ended_at ? ' · ' + fmtDate(p.ended_at) : ''}</li>)}
          </ul>}</>}
      </section>

      <section className="ob-card">
        <h3>Checkpoints de recuperação</h3>
        <p className="st-row-desc">Ficam <b>locais</b> (nunca vão ao GitHub sozinhos). Resumos do modelo nascem como <i>proposta</i>; só viram contexto confiável depois que você valida.</p>
        <div className="ob-actions"><button className="confirm-btn" disabled={busy || !conv} onClick={create} data-testid="ob-ck-create"><Icon name="plus" /> {busy ? 'Trabalhando…' : 'Criar checkpoint agora'}</button></div>
        {msg && <div className={'st-msg ' + msg.kind} role="status" data-testid="ob-ck-msg">{msg.text}</div>}
        {cks.length === 0 && <div className="st-row-desc">Nenhum checkpoint ainda.</div>}
        {cks.map(c => (
          <div key={c.id} className="ob-prop" data-testid="ob-ck">
            <div className="ob-line"><b>{CK_KIND[c.kind] || c.kind}</b> <span className={'ob-badge ' + (c.status === 'validated' ? 'ob-ok' : c.status === 'rejected' ? 'ob-err' : 'ob-warn')}>{CK_STATUS[c.status]}</span>
              <span className="st-row-desc"> {fmtDate(c.created_at)}{c.published_rel ? ` · publicado em ${c.published_rel}` : ''}</span></div>
            {c.status === 'rejected' ? null : <textarea className="txt" rows={4} value={edit[c.id] ?? c.text} onChange={e => setEdit(x => ({ ...x, [c.id]: e.target.value }))} aria-label="Texto do checkpoint" />}
            <div className="ob-actions">
              {c.status !== 'validated' && c.status !== 'rejected' && <button className="ob-link" onClick={() => setStatus(c, 'validated')} data-testid="ob-ck-validate">validar</button>}
              {c.status === 'validated' && !c.published_rel && <button className="ob-link" onClick={() => publish(c)} data-testid="ob-ck-publish">publicar na base</button>}
              {c.status !== 'rejected' && edit[c.id] !== undefined && edit[c.id] !== c.text && <button className="ob-link" onClick={() => setStatus(c, c.status)}>salvar edição</button>}
              {c.status !== 'rejected' && <button className="ob-link" onClick={() => setStatus(c, 'rejected')}>rejeitar</button>}
            </div>
          </div>))}
      </section>

      <section className="ob-card">
        <h3>Diretrizes permanentes</h3>
        <p className="st-row-desc">Orientam o jeito de gerenciar (numeração de prompts, formato dos relatórios etc.). <b>Nunca</b> alteram as regras inegociáveis: o Brain não executa comandos, não escreve em código, não faz deploy e não acessa credenciais.</p>
        <label className="st-row-desc" htmlFor="ob-ins-g">Globais (valem para todos os Brains)</label>
        <textarea id="ob-ins-g" className="txt" rows={3} maxLength={6000} value={ins.global} onChange={e => setIns(x => ({ ...x, global: e.target.value }))} data-testid="ob-ins-global" />
        <div className="ob-actions"><button className="confirm-btn" disabled={busy || ins.global === insOrig.global} onClick={() => saveIns('global')} data-testid="ob-ins-global-save">Salvar globais</button></div>
        {project !== 'global' && <>
          <label className="st-row-desc" htmlFor="ob-ins-p">Deste projeto</label>
          <textarea id="ob-ins-p" className="txt" rows={3} maxLength={6000} value={ins.project} onChange={e => setIns(x => ({ ...x, project: e.target.value }))} data-testid="ob-ins-project" />
          <div className="ob-actions"><button className="confirm-btn" disabled={busy || ins.project === insOrig.project} onClick={() => saveIns('project')} data-testid="ob-ins-project-save">Salvar do projeto</button></div></>}
        <div className="st-row-desc">O arquivo <code>BRAIN.md</code> da base também é lido como orientação (tratado como dado: não concede permissões).</div>
      </section>
    </div>
  )
}
