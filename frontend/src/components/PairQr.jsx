import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { copyToClipboard } from '../utils/clipboard'
import { qrPath } from '../utils/qr'
import Icon from './Icon'

/**
 * Pareamento do celular por QR Code (P29).
 *
 * Gera um código de uso único (10 min) em POST /api/pair/code — o servidor só aceita
 * pedido do próprio PC ou de usuário logado — e mostra o QR do link /pair?code=...
 * Quem escaneia entra direto (ou, sem administrador ainda, cria o admin no celular).
 */

export function Qr({ text, size }) {
  const q = qrPath(text)
  return (
    <svg
      viewBox={`0 0 ${q.size} ${q.size}`} width={size} height={size}
      role="img" aria-label="QR Code de pareamento" shapeRendering="crispEdges"
      style={{ background: '#fff', borderRadius: 10, display: 'block' }}
    >
      <path d={q.path} fill="#000" />
    </svg>
  )
}

function mmss(s) {
  const m = Math.floor(s / 60)
  return `${m}:${String(s % 60).padStart(2, '0')}`
}

const WARN_HTTP = 'Rede de casa usa HTTP sem criptografia: use só em rede confiável.'
const WARN_MIC = 'Em HTTP o microfone não funciona.'

function LinkRow({ title, url, warn, onCopied }) {
  const [done, setDone] = useState(false)
  if (!url) return null
  return (
    <div style={{ marginTop: 10, textAlign: 'left' }}>
      <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 3 }}>{title}</div>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <code style={{ flex: 1, fontSize: 11, wordBreak: 'break-all', color: 'var(--fg)' }}>{url.replace(/code=.*/, 'code=…')}</code>
        <button className="confirm-btn" style={{ padding: '4px 10px', fontSize: 12 }}
          onClick={async () => { await copyToClipboard(url); setDone(true); onCopied?.(); setTimeout(() => setDone(false), 1500) }}>
          {done ? <>{"Copiado "}<Icon name="check" /></> : 'Copiar'}
        </button>
      </div>
      {warn && <div style={{ fontSize: 11, color: 'var(--t-amber)', marginTop: 3 }}><Icon name="warn" /> {warn}</div>}
    </div>
  )
}

export default function PairQr({ qrSize = 220, onData }) {
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(false)
  const [left, setLeft] = useState(0)

  const generate = useCallback(async () => {
    setLoading(true); setErr('')
    try {
      const r = await api('/api/pair/code', {}, { noRetry: true, timeout: 15000 })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) { setData(null); setErr(d.error || `Não foi possível gerar o código (HTTP ${r.status}).`); return }
      setData(d); setLeft(d.expires_in || 600); onData?.(d)
    } catch { setErr('Sem resposta do Órbita.') }
    finally { setLoading(false) }
  }, [onData])

  useEffect(() => { generate() }, [generate])
  useEffect(() => {
    if (!data) return undefined
    const id = setInterval(() => setLeft(l => (l > 0 ? l - 1 : 0)), 1000)
    return () => clearInterval(id)
  }, [data])

  const links = data?.links || {}
  const main = links.public || links.https || links.tailscale || links.lan
  const expired = !!data && left <= 0
  const isLan = main && main === links.lan && !links.tailscale && !links.public

  return (
    <div style={{ textAlign: 'center' }}>
      {err && <div style={{ color: 'var(--red, #f87171)', fontSize: 13, marginBottom: 8 }}>{err}</div>}
      {!data && !err && <div style={{ fontSize: 13 }}>Gerando código…</div>}

      {data && !main && (
        <div style={{ borderLeft: '3px solid #f59e0b', paddingLeft: 10, textAlign: 'left', fontSize: 13 }}>
          <b>Nenhum endereço para o celular foi detectado.</b>
          <br />Instale e ligue o Tailscale no PC e no celular (mesma conta) ou conecte o PC ao Wi-Fi e toque em “Gerar novo QR”.
        </div>
      )}

      {data && main && (
        <>
          <div style={{ display: 'inline-block', position: 'relative', opacity: expired ? 0.15 : 1 }}>
            <Qr text={main} size={qrSize} />
          </div>
          {expired && <div style={{ fontWeight: 700, margin: '8px 0' }}>Este QR expirou. Gere um novo.</div>}
          {!expired && (
            <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 8 }}>
              {data.needs_admin
                ? 'Escaneie com a câmera do celular para criar o administrador por lá.'
                : 'Escaneie com a câmera do celular: ele entra sem digitar senha.'}
              {' '}Vale por {mmss(left)} e só uma vez.
            </div>
          )}
          <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 4 }}>
            {links.public ? 'Endereço público'
              : links.https ? 'HTTPS do Tailscale — microfone liberado; o login vale neste endereço'
              : links.tailscale ? 'Tailscale — o link é criptografado e funciona de qualquer lugar'
                : 'Rede de casa (mesmo Wi-Fi)'}
          </div>
          {isLan && <div style={{ fontSize: 12, color: 'var(--t-amber)', marginTop: 4 }}><Icon name="warn" /> {WARN_HTTP}</div>}
          {!expired && (
            <>
              <LinkRow title="Copiar link do celular" url={main} />
              {main === links.https && <LinkRow title="Alternativa em HTTP (Tailscale)" url={links.tailscale} warn={WARN_MIC} />}
              {(links.https || links.tailscale) && links.lan && <LinkRow title="Rede de casa (mesmo Wi-Fi)" url={links.lan} warn={links.https ? `${WARN_HTTP} ${WARN_MIC}` : WARN_HTTP} />}
            </>
          )}
        </>
      )}

      <div style={{ marginTop: 12 }}>
        <button className="confirm-btn" onClick={generate} disabled={loading}>
          {loading ? 'Gerando…' : <><Icon name="refresh" />{" Gerar novo QR"}</>}
        </button>
      </div>
    </div>
  )
}
