import React, { useEffect, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { useMsgStates, lastForKey, STATE_LABEL, ACTIVE, NEEDS_ATTENTION, dismiss } from '../../utils/msgStates'
import Icon from '../Icon'
import RecoverSessionModal from './RecoverSessionModal'

/** Órbita P1.1 — faixa com o estado REAL da última mensagem da aba (nunca "enviada" sem confirmação). */
export default function RunStatusStrip() {
  const { state } = useApp()
  const { activeKey, sseDisconnected } = state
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
  return (
    <>
      <div className={'run-strip run-strip--' + (attention ? 'warn' : done ? 'ok' : 'live')} role="status"
        data-testid="run-status" data-state={st}>
        <Icon name={attention ? 'warn' : done ? 'done' : 'working'} size="sm" />
        <span className="run-strip-label">{STATE_LABEL[st] || st}{slow ? ' — o Órbita ainda não confirmou' : ''}</span>
        {st === 'unknown' && <span className="run-strip-hint">Não repetimos sozinhos: pode ter alterado arquivos.</span>}
        {attention && <button className="st-btn st-btn--sm" data-testid="run-recover" onClick={() => setOpen(true)}>Recuperar sessão</button>}
        {(attention || done) && last && <button className="st-btn st-btn--sm" aria-label="Dispensar" onClick={() => dismiss(last.msg_id)}>OK</button>}
      </div>
      {open && <RecoverSessionModal sessionKey={activeKey} onClose={() => setOpen(false)} />}
    </>
  )
}
