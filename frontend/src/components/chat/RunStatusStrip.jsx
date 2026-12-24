import React, { useEffect, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { useMsgStates, lastForKey, STATE_LABEL, ACTIVE, NEEDS_ATTENTION, dismiss, setMsgState } from '../../utils/msgStates'
import { api } from '../../api'
import Icon from '../Icon'
import RecoverSessionModal from './RecoverSessionModal'

/** Órbita P1.1 — faixa com o estado REAL da última mensagem da aba (nunca "enviada" sem confirmação). */
export default function RunStatusStrip() {
  const { state } = useApp()
  const { activeKey, sseDisconnected } = state
  const { dispatch } = useApp()
  const [cancelMsg, setCancelMsg] = useState('')
  const snap = useMsgStates()
  const last = activeKey ? lastForKey(snap, activeKey) : null
  const [open, setOpen] = useState(false)
  const [, tick] = useState(0)
  const done = last?.state === 'done' || last?.state === 'cancelled'
  useEffect(() => {
    if (!done) return undefined
    const t = setTimeout(() => dismiss(last.msg_id), 3500)
    return () => clearTimeout(t)
  }, [done, last?.msg_id])
  useEffect(() => { const t = setInterval(() => tick(n => n + 1), 5000); return () => clearInterval(t) }, [])
  if (!last && !sseDisconnected) return null
  const st = (sseDisconnected && last && ACTIVE.includes(last.state)) ? 'disconnected' : (last?.state || 'disconnected')
  const attention = NEEDS_ATTENTION.includes(st)
  const slow = ACTIVE.includes(st) && last && Date.now() - last.ts > 20000 && st === 'sending'
  // P10.1.26: item que ainda NÃO começou pode ser cancelado com segurança; o texto volta ao campo (nada se perde).
  const cancellable = !!last && ['received', 'queued'].includes(st)
  const waitedS = last && cancellable ? Math.floor((Date.now() - (last.since || last.ts)) / 1000) : 0
  async function cancelPending() {
    setCancelMsg('')
    try {
      const r = await api('/api/runs/cancel', { key: activeKey, msg_id: last.msg_id }, { noRetry: true, timeout: 15000 })
      const j = await r.json().catch(() => ({}))
      if (r.ok && j.ok) {
        setMsgState(last.msg_id, activeKey, 'cancelled')
        if (j.text) dispatch({ type: 'SET_PREFILL', text: j.text })
        dispatch({ type: 'SET_FLASH', flash: { text: 'Envio cancelado antes de iniciar — o texto voltou ao campo.', kind: 'ok', duration: 3000 } })
      } else setCancelMsg(j.error || 'Não foi possível cancelar agora.')
    } catch { setCancelMsg('Sem resposta do Órbita. Use "Recuperar sessão".') }
  }
  return (
    <>
      <div className={'run-strip run-strip--' + (attention ? 'warn' : done ? 'ok' : 'live')} role="status"
        data-testid="run-status" data-state={st}>
        <Icon name={attention ? 'warn' : done ? 'done' : 'working'} size="sm" />
        <span className="run-strip-label">{STATE_LABEL[st] || st}{slow ? ' — o Órbita ainda não confirmou' : ''}</span>
        {cancellable && last.wait && <span className="run-strip-hint" data-testid="run-wait">{last.wait}{waitedS >= 5 ? ` (há ${waitedS} s)` : ''}</span>}
        {st === 'failed' && last?.error && <span className="run-strip-hint" data-testid="run-error">{last.error === 'stage_timeout' ? 'Uma etapa do envio não respondeu a tempo.' : last.error === 'orphan_pending' ? 'A mensagem ficou sem executor.' : last.error}</span>}
        {cancellable && <button className="st-btn st-btn--sm" data-testid="run-cancel-pending" onClick={cancelPending}>Cancelar envio</button>}
        {cancellable && waitedS >= 20 && <button className="st-btn st-btn--sm" data-testid="run-recover" onClick={() => setOpen(true)}>Diagnosticar</button>}
        {cancelMsg && <span className="run-strip-hint" role="alert">{cancelMsg}</span>}
        {st === 'unknown' && <span className="run-strip-hint">Não repetimos sozinhos: pode ter alterado arquivos.</span>}
        {attention && <button className="st-btn st-btn--sm" data-testid="run-recover" onClick={() => setOpen(true)}>Recuperar sessão</button>}
        {(attention || done) && last && <button className="st-btn st-btn--sm" aria-label="Dispensar" onClick={() => dismiss(last.msg_id)}>OK</button>}
      </div>
      {open && <RecoverSessionModal sessionKey={activeKey} onClose={() => setOpen(false)} />}
    </>
  )
}
