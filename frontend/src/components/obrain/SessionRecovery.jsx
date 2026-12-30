// P10.1.33 — execução interrompida/parada/desconhecida: mostra o MOTIVO real (do servidor) e as ações seguras.
//  · "Retomar sessão": reabre a aba na MESMA sessão do Claude (resume). NÃO reenvia o prompt e NÃO cria execução.
//  · "Recuperar relatório": extrai da transcrição local a última resposta final do agente ("recuperado — pode estar incompleto"). Nunca inventa.
// Nada é reexecutado automaticamente; os botões ficam travados durante a chamada (e o servidor é idempotente: duplo clique/outra janela não duplicam).
import React, { useState } from 'react'
import { oPost } from './obrainApi'
import { putRun } from './execStore'
import { useApp } from '../../context/AppContext'

export default function SessionRecovery({ run, project, view }) {
  const { state, dispatch } = useApp()
  const real = run.real || {}
  const [busy, setBusy] = useState('')
  const [note, setNote] = useState(null)
  // P10.1.45: execução concluída pode ter capturado uma mensagem intermediária (versões antigas): só a ação de recuperar, por clique
  const done = view === 'completed' && !!real.can_recover
  if (!done && !['interrupted', 'stopped', 'unknown'].includes(view)) return null
  const act = async (kind) => {
    if (busy) return
    setBusy(kind); setNote(null)
    try {
      const r = kind === 'resume' ? await oPost('prompts/runs/resume', { run_id: run.id }) : await oPost('prompts/runs/recover-report', { run_id: run.id })
      if (r.run) putRun(project, r.run)
      if (!r.ok) setNote({ err: true, text: r.error || 'Não foi possível concluir a ação.' })
      else if (kind === 'resume') {
        setNote({ text: `Sessão retomada${r.already_open ? ' (a aba já estava aberta)' : ''}. O prompt NÃO foi reenviado e nenhuma execução nova foi criada.` })
        if (r.key && state.tabs?.[r.key]) dispatch({ type: 'SWITCH_TAB', key: r.key })
      } else setNote({ text: r.changed ? (done ? 'Relatório atualizado com a última resposta final da transcrição. A versão anterior ficou guardada.' : 'Relatório recuperado da transcrição local (pode estar incompleto). Revise antes de enviar ao Brain.') : 'Esta execução já tem relatório; nada foi alterado.' })
    } catch (e) { setNote({ err: true, text: 'Falha de conexão; nada foi alterado.' }) } finally { setBusy('') }
  }
  if (done) return (
    <div className="ob-actions ob-xactions" data-testid="ob-xrecovery" data-state={view}>
      <button className="confirm-btn ob-xbtn" disabled={!!busy} onClick={() => act('recover')} data-testid="ob-xrecover" title="Relê a transcrição local e usa a última resposta final do agente">{busy === 'recover' ? 'Recuperando…' : 'Recuperar relatório'}</button>
      {note && <span className={'st-row-desc' + (note.err ? ' ob-err' : '')} role={note.err ? 'alert' : 'status'} data-testid="ob-xrecovery-note">{note.text}</span>}
    </div>
  )
  return (
    <div className={'st-msg ' + (view === 'unknown' ? 'err' : '')} role="status" data-testid="ob-xrecovery" data-state={view}>
      <div data-testid="ob-xreason">{real.reason || 'O Órbita não tem evidência suficiente sobre como esta execução terminou.'} <b>Nada foi reexecutado.</b></div>
      <div className="ob-actions ob-xactions">
        {real.can_resume && <button className="confirm-btn ob-primary ob-xbtn" disabled={!!busy} onClick={() => act('resume')} data-testid="ob-xresume">{busy === 'resume' ? 'Retomando…' : 'Retomar sessão'}</button>}
        {real.can_recover && <button className="confirm-btn ob-xbtn" disabled={!!busy} onClick={() => act('recover')} data-testid="ob-xrecover">{busy === 'recover' ? 'Recuperando…' : 'Recuperar relatório'}</button>}
      </div>
      {real.can_recover && <div className="st-row-desc" data-testid="ob-xrecover-help">“Recuperar relatório” anexa a esta execução o relatório lido da transcrição local. Se a transcrição mostra uma resposta final do agente, a execução passa a “Concluído com relatório (recuperado)”. Nada é marcado sozinho, e você também pode usar “Enviar ao Brain” na aba.</div>}
      {note && <div className={'st-row-desc' + (note.err ? ' ob-err' : '')} role={note.err ? 'alert' : 'status'} data-testid="ob-xrecovery-note">{note.text}</div>}
    </div>
  )
}
