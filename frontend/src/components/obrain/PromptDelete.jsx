// P10.1.33 — exclusão segura de prompt. Se há sessão do Claude vinculada, o aviso oferece:
//  · Manter a sessão (padrão): continua acessível no histórico de abas;  · Encerrar a sessão também: exige confirmação.
// Nunca apaga transcrições do Claude Code, execuções nem relatórios (só marca o prompt como excluído).
import React, { useState } from 'react'
import { oGet, oPost } from './obrainApi'

export function PromptDeleteButton({ project, code, onDeleted }) {
  const [dlg, setDlg] = useState(null)       // {preview}
  const [mode, setMode] = useState('keep')
  const [sure, setSure] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const open = async () => {
    setErr(''); setMode('keep'); setSure(false)
    const r = await oGet('prompts/delete-preview', { project, code })
    if (!r.ok) { setErr(r.error || 'Não foi possível verificar as sessões.'); setDlg({ preview: { sessions: [] } }); return }
    setDlg({ preview: r })
  }
  const go = async () => {
    if (busy) return
    setBusy(true); setErr('')
    const r = await oPost('prompts/delete', { project, code, session: mode, confirm: mode === 'close' ? sure : false })
    setBusy(false)
    if (!r.ok) { setErr(r.error || 'Não foi possível excluir.'); return }
    setDlg(null); onDeleted?.(r)
  }
  const sess = dlg?.preview?.sessions || []
  return (
    <>
      <button className="confirm-btn" onClick={open} data-testid="ob-pcard-delete">Excluir prompt</button>
      {dlg && <div className="ob-modal" role="dialog" aria-modal="true" aria-label={`Excluir ${code}`} data-testid="ob-delete-dialog">
        <div className="ob-modal-body">
          <h3 className="ob-h">Excluir {code}?</h3>
          <p className="st-row-desc">O prompt sai da lista. Execuções, relatórios e as transcrições do Claude Code <b>não são apagados</b>.</p>
          {sess.length > 0 && <fieldset className="ob-ret" data-testid="ob-delete-sessions">
            <legend>Há {sess.length} sessão(ões) do Claude vinculada(s) a este prompt{dlg.preview.active ? ' — uma está em execução' : ''}</legend>
            <ul className="st-row-desc">{sess.map(s => <li key={s.run_id}>tentativa {s.attempt} · {s.label}{s.claude_session_id ? ` · sessão ${String(s.claude_session_id).slice(0, 8)}` : ''}</li>)}</ul>
            <label className="ob-radio"><input type="radio" name="dsess" checked={mode === 'keep'} onChange={() => setMode('keep')} data-testid="ob-delete-keep" />
              <span><b>Manter a sessão</b> (padrão): ela continua acessível no histórico de abas.</span></label>
            <label className="ob-radio"><input type="radio" name="dsess" checked={mode === 'close'} onChange={() => setMode('close')} data-testid="ob-delete-close" />
              <span><b>Encerrar a sessão também</b>: fecha a aba (reabrível); a transcrição é preservada.</span></label>
            {mode === 'close' && <label className="ob-radio ob-sub"><input type="checkbox" checked={sure} onChange={e => setSure(e.target.checked)} data-testid="ob-delete-confirm" />
              <span>Confirmo que quero encerrar a(s) sessão(ões) também.</span></label>}
          </fieldset>}
          {err && <div className="st-msg err" role="alert" data-testid="ob-delete-err">{err}</div>}
          <div className="ob-actions">
            <button className="confirm-btn ob-primary" disabled={busy || (mode === 'close' && !sure)} onClick={go} data-testid="ob-delete-go">{busy ? 'Excluindo…' : 'Excluir prompt'}</button>
            <button className="confirm-btn" onClick={() => setDlg(null)} data-testid="ob-delete-cancel">Cancelar</button>
          </div>
        </div>
      </div>}
    </>
  )
}
