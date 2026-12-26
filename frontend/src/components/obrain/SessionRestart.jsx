// P10.1.34 — reiniciar a sessão do Brain (sem perder nada) e copiar o diagnóstico de um erro interno.
import React, { useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, copyText } from './obrainApi'

export const DIAG_RE = /código (BRN-[A-Za-z0-9]+-[0-9A-F]{4})/

/** Painel de confirmação + botão. `session` vem de /run ou /conversation; `onDone` recarrega a conversa. */
export function RestartSessionBox({ conv, session, onDone, compact = false, suggestion = null }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const running = !!session?.running
  const go = async () => {
    setBusy(true); setMsg(null)
    const r = await oPost('session/restart', { conv_id: conv.id, expected_session_id: session?.active?.id || '', force: false })
    setBusy(false)
    if (!r.ok) { setMsg({ kind: 'err', text: r.error || 'Não foi possível reiniciar a sessão.' }); return }
    setOpen(false)
    setMsg({ kind: 'ok', text: r.restarted ? 'Sessão reiniciada. Nada foi apagado; o contexto será reconstruído no próximo envio.' : 'A sessão já havia sido reiniciada em outra janela.' })
    onDone?.()
  }
  return (
    <div className="ob-restart" data-testid="ob-restart">
      {!open && <div className="ob-actions"><button type="button" className={'confirm-btn' + (suggestion ? ' ob-primary' : '')} disabled={!conv || busy} onClick={() => { setOpen(true); setMsg(null) }} data-testid="ob-restart-open">
        <Icon name="refresh" size={13} /> Reiniciar sessão do Brain</button></div>}
      {open && <div className="ob-restart-confirm" role="alertdialog" aria-label="Confirmar reinício da sessão do Brain" data-testid="ob-restart-confirm">
        <b>Reiniciar a sessão do Brain desta conversa?</b>
        <ul className="ob-list">
          <li><b>O que acontece:</b> a sessão atual do Claude desta conversa é encerrada e uma nova começa no próximo envio. O Órbita reconstrói o contexto com as instruções efetivas, a memória e a base do projeto, as mensagens recentes e os relatórios pendentes.</li>
          <li><b>O que não muda:</b> mensagens, relatórios, anexos, memórias, prompts e vínculos continuam exatamente como estão. O id da sessão antiga fica registrado.</li>
          <li><b>Alcance:</b> só esta conversa e este projeto.</li>
        </ul>
        {running && <div className="st-msg err" role="status">Há uma resposta em andamento. Aguarde terminar ou cancele-a antes de reiniciar.</div>}
        <div className="ob-actions">
          <button type="button" className="confirm-btn ob-primary" disabled={busy || running} onClick={go} data-testid="ob-restart-confirm-btn">{busy ? 'Reiniciando…' : 'Reiniciar sessão'}</button>
          <button type="button" className="ob-link" disabled={busy} onClick={() => setOpen(false)} data-testid="ob-restart-cancel">Cancelar</button>
        </div>
      </div>}
      {msg && !compact && <div className={'st-msg ' + msg.kind} role="status" data-testid="ob-restart-msg">{msg.text}</div>}
      {msg && compact && msg.kind === 'err' && <div className="st-msg err" role="status" data-testid="ob-restart-msg">{msg.text}</div>}
    </div>
  )
}

/** Sugestão (um clique) quando a sessão falha repetidamente. Nunca reinicia sozinha. */
export function RestartSuggestion({ conv, session, onDone }) {
  const s = session?.suggest_restart
  if (!s || !conv) return null
  return (
    <div className="ob-restartbar" role="note" data-testid="ob-restart-suggest">
      <span className="st-row-desc"><Icon name="warn" size={12} /> {s.text}</span>
      <RestartSessionBox conv={conv} session={session} onDone={onDone} compact suggestion />
    </div>
  )
}

/** "Copiar diagnóstico" para mensagens de erro interno (texto redigido no servidor: sem conversa, caminhos pessoais nem segredos). */
export function DiagnosticButton({ conv, content }) {
  const [st, setSt] = useState('')
  const m = DIAG_RE.exec(content || '')
  if (!m || !conv) return null
  const copy = async () => {
    setSt('…')
    const r = await oGet('diagnostic', { conv: conv.id, code: m[1] })
    if (!r.ok) { setSt('indisponível'); return }
    setSt((await copyText(r.text)) ? 'copiado ✓' : 'não foi possível copiar')
  }
  return <div className="ob-actions"><button type="button" className="ob-link" onClick={copy} data-testid="ob-copy-diag"><Icon name="copy" size={12} /> Copiar diagnóstico</button>{st && <span className="st-row-desc" role="status"> {st}</span>}</div>
}
