// P10.1.53 — os dois únicos indicadores de um Brain (cabeçalho e lista lateral): abas abertas e prompts não executados.
import React from 'react'
import { AppWindow } from 'lucide-react'
import { indicatorLabels } from '../../utils/brainTabs'

export default function BrainBadges({ open, running, pending, testid, onPending }) {
  const label = indicatorLabels({ tabs: open, running, pending })
  const Pend = onPending ? 'button' : 'span'
  return (
    <>
      {open > 0 && <span className={'sb-brain-tabs' + (running > 0 ? ' run' : '')} role="img" title={label.tabs} aria-label={label.tabs} data-testid={`${testid}-tabs`}><AppWindow size={12} aria-hidden="true" />{open}</span>}
      {pending > 0 && <Pend {...(onPending ? { type: 'button', onClick: onPending } : { role: 'img' })} className="sb-brain-ind pend" title={label.pending} aria-label={label.pending} data-testid={`${testid}-pend`}>{pending}</Pend>}
    </>
  )
}
