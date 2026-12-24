// P10.1.27 — cartão de mensagem sugerida pelo Brain (bloco ```orbita-mensagem```). O servidor JÁ registrou a sugestão na aba Mensagens
// ("pendente de envio"); o cartão só mostra o texto e permite copiar. Copiar NÃO marca como enviada e o Órbita nunca envia nada.
import React, { useState } from 'react'
import Icon from '../Icon'
import { copyText } from './obrainApi'
import { obrainSet } from './obrainStore'

export function parseMensagem(code) {
  const [head, ...rest] = String(code || '').split(/\n---/)
  const f = {}
  for (const ln of head.split('\n')) { const m = /^\s*(para|canal|assunto)\s*:\s*(.*)$/i.exec(ln); if (m) f[m[1].toLowerCase()] = m[2].trim() }
  return { to: f.para || '', channel: f.canal || '', subject: f.assunto || '', body: rest.join('\n---').replace(/^-*\n?/, '').trim() }
}

export function MensagemBlock({ code }) {
  const m = parseMensagem(code)
  const [copied, setCopied] = useState(false)
  if (!m.to || !m.subject || !m.body) return <pre className="ob-pcard-body">{code}</pre>     // bloco fora do protocolo: só texto
  return (
    <div className="ob-pcard ob-mcard" data-testid="ob-mcard">
      <div className="ob-pcard-head">
        <span className="ob-pcard-id">✉</span>
        <span className="ob-pcard-title ob-grow">{m.subject} · para {m.to}{m.channel ? ` (${m.channel})` : ''}</span>
        <span className="ob-badge ob-muted">sugestão · pendente de envio</span>
        <button className="ob-ico" onClick={async () => { await copyText(m.body); setCopied(true); setTimeout(() => setCopied(false), 1500) }} title="Copiar (não marca como enviada)" aria-label="Copiar mensagem" data-testid="ob-mcard-copy"><Icon name="copy" size={14} />{copied && <span className="ob-ico-t">Copiado</span>}</button>
        <button className="ob-link" onClick={() => obrainSet({ tab: 'mensagens' })} data-testid="ob-mcard-open">abrir em Mensagens</button>
      </div>
      <pre className="ob-pcard-body">{m.body}</pre>
    </div>
  )
}
