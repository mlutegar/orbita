import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../../api'
import { copyToClipboard } from '../../utils/clipboard'

const KIND_TEXT = {
  version_incompatible: 'O Claude Code usado pelo Órbita está desatualizado para o modelo desta aba.',
}

/** Órbita P1.1 — "Recuperar sessão": estado real, alternativas seguras, sem repetir nada sozinho. */
export default function RecoverSessionModal({ sessionKey, onClose }) {
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')
  const [draft, setDraft] = useState(null)
  const [confirmCancel, setConfirmCancel] = useState(false)

  const inspect = useCallback(async () => {
    try {
      const r = await api('/api/session/recover', { key: sessionKey }, { noRetry: true, timeout: 20000 })
      setData(await r.json())
    } catch { setMsg('Sem resposta do Órbita.') }
  }, [sessionKey])
  useEffect(() => { inspect() }, [inspect])

  async function act(action, extra) {
    setBusy(action); setMsg('')
    try {
      const r = await api('/api/session/recover', { key: sessionKey, action, ...extra }, { noRetry: true, timeout: 30000 })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) setMsg((d.error || 'Não foi possível concluir.') + (d.next_step ? ' ' + d.next_step : ''))
      else if (action === 'draft') setDraft(d)
      else { setMsg(action === 'cancel' ? 'Execução cancelada.' : 'Sessão retomada. Nenhuma mensagem foi reenviada.'); inspect() }
    } catch { setMsg('Sem resposta do Órbita.') }
    setBusy(''); setConfirmCancel(false)
  }
  async function copyDiag() {
    try {
      const r = await apiFetch('/api/session/diagnostic?key=' + encodeURIComponent(sessionKey))
      const d = await r.json()
      setMsg((await copyToClipboard(d.text)) ? 'Diagnóstico copiado (sem conteúdo de conversas).' : 'Não foi possível copiar.')
    } catch { setMsg('Não foi possível montar o diagnóstico.') }
  }
  const opt = id => (data?.options || []).find(o => o.id === id)
  return (
    <div className="modal-overlay confirm-overlay" role="dialog" aria-modal="true" data-testid="recover-modal" onClick={onClose}>
      <div className="confirm-box" style={{ maxWidth: 520, maxHeight: "85vh", overflow: "auto" }} onClick={e => e.stopPropagation()}>
        <h3>Recuperar sessão</h3>
        {!data && !msg && <p>Consultando o estado real da execução…</p>}
        {data && (
          <>
            <ul className="recover-facts">
              <li>Execução: <b>{data.busy ? 'ocupada' : 'livre'}</b>{data.stuck === 'process_dead' ? ' — o processo já terminou (nunca vai concluir)' : data.stuck === 'no_activity' ? ' — sem atividade há bastante tempo' : ''}</li>
              <li>Processo do Claude: <b>{data.process_alive === true ? 'ativo' : data.process_alive === false ? 'encerrado' : 'não iniciado'}</b></li>
              <li>Mensagens pendentes: <b>{(data.pending || []).length}</b></li>
              <li>Histórico: <b>preservado</b></li>
            </ul>
            {data.incompatible && <p className="recover-warn">{KIND_TEXT[data.incompatible.kind] || data.incompatible.message} {data.incompatible.next_step}</p>}
            {data.warning && <p className="recover-warn">{data.warning}</p>}
            <div className="recover-actions">
              {opt('reconnect') && <button className="st-btn st-btn--primary" disabled={!!busy || !!data.incompatible} data-testid="recover-reconnect" onClick={() => act('reconnect')}>Retomar a conversa</button>}
              {opt('cancel') && !confirmCancel && <button className="st-btn" disabled={!!busy} data-testid="recover-cancel" onClick={() => setConfirmCancel(true)}>Cancelar execução travada…</button>}
              {confirmCancel && <button className="st-btn st-btn--danger" disabled={!!busy} data-testid="recover-cancel-confirm" onClick={() => act('cancel', { confirm: true })}>Confirmar cancelamento (só esta aba)</button>}
              {opt('draft') && <button className="st-btn" disabled={!!busy} onClick={() => act('draft')}>Sessão de recuperação (contexto revisado)</button>}
              <button className="st-btn" onClick={copyDiag}>Copiar diagnóstico da sessão</button>
            </div>
          </>
        )}
        {draft && (
          <div>
            <p style={{ fontSize: 12 }}>{draft.note} ({draft.included_turns} de {draft.total_turns} trocas.) Revise antes de colar numa nova aba.</p>
            <textarea className="txt" readOnly style={{ width: '100%', height: 140, fontSize: 12 }} value={draft.draft} />
            <button className="st-btn" onClick={async () => setMsg((await copyToClipboard(draft.draft)) ? 'Rascunho copiado.' : 'Não foi possível copiar.')}>Copiar rascunho</button>
          </div>
        )}
        {msg && <p role="status" data-testid="recover-msg">{msg}</p>}
        <div style={{ textAlign: 'right', marginTop: 10 }}><button className="st-btn" onClick={onClose}>Fechar</button></div>
      </div>
    </div>
  )
}
