import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useUiActions } from '../context/UiActionsContext'
import { apiFetch } from '../api'
import { copyToClipboard } from '../utils/clipboard'
import { qrPath } from '../utils/qr'
import PairQr from './PairQr'
import Icon from './Icon'

/** Consulta /api/mobile-link. `available:false` = instância de servidor sem PUBLIC_URL. */
export async function fetchMobileLinks() {
  const r = await apiFetch('/api/mobile-link', { timeout: 12000 })
  if (!r.ok) throw new Error('HTTP ' + r.status)
  return r.json()
}

/**
 * Hook: o botão "Abrir no celular" só aparece se o servidor disser que há o que
 * mostrar (some na instância de servidor sem PUBLIC_URL).
 */
let availableProbe = null   // uma consulta só por carregamento (detectar IP é caro)
export function useMobileLinkAvailable() {
  const [ok, setOk] = useState(false)
  useEffect(() => {
    let alive = true
    availableProbe = availableProbe || fetchMobileLinks().then(d => d.available !== false).catch(() => { availableProbe = null; return false })
    availableProbe.then(v => { if (alive) setOk(v) })
    return () => { alive = false }
  }, [])
  return ok
}

function Qr({ text, size }) {
  const q = qrPath(text)
  return (
    <svg
      viewBox={`0 0 ${q.size} ${q.size}`}
      width={size} height={size}
      role="img" aria-label="QR Code do link"
      shapeRendering="crispEdges"
      style={{ background: '#fff', borderRadius: 10, display: 'block' }}
    >
      <path d={q.path} fill="#000" />
    </svg>
  )
}

function CopyBtn({ text, label = 'Copiar', small }) {
  const [done, setDone] = useState(false)
  return (
    <button
      className="confirm-btn"
      style={small ? { padding: '4px 10px', fontSize: 12 } : undefined}
      onClick={async () => {
        await copyToClipboard(text)
        setDone(true)
        setTimeout(() => setDone(false), 1500)
      }}
    >{done ? <>{"Copiado "}<Icon name="check" /></> : label}</button>
  )
}

// com HTTPS disponível, o token nunca aparece escrito (Copiar leva o link inteiro)
const mask = url => url.replace(/([?&]t=)[^&]+/, '$1…')

function SmallLink({ title, url, warn }) {
  if (!url) return null
  return (
    <div style={{ marginTop: 10 }}>
      <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 3 }}>{title}</div>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <code style={{ flex: 1, fontSize: 11, wordBreak: 'break-all', color: 'var(--fg)' }}>{mask(url)}</code>
        <CopyBtn text={url} small />
      </div>
      {warn && <div style={{ fontSize: 11, color: 'var(--t-amber)', marginTop: 3 }}><Icon name="warn" /> {warn}</div>}
    </div>
  )
}

export default function MobileLinkModal() {
  const { register } = useUiActions()
  const [open, setOpen] = useState(false)
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(false)
  const boxRef = useRef(null)

  const load = useCallback(async () => {
    setLoading(true); setErr('')
    try { setData(await fetchMobileLinks()) }
    catch (e) { setErr('Não foi possível obter os links (' + e.message + ').') }
    finally { setLoading(false) }
  }, [])

  useEffect(() => register('openMobileLink', () => { setOpen(true); load() }), [register, load])

  useEffect(() => {
    if (!open) return
    const onKey = e => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', onKey)
    boxRef.current?.focus()
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  if (!open) return null

  const main = data?.public || data?.https || data?.tailscale
  const noTs = data && !main
  const micWarn = data?.https ? 'Em HTTP o microfone não funciona.' : undefined

  return (
    <div className="modal-overlay confirm-overlay" onClick={() => setOpen(false)}>
      <div
        className="confirm-box" ref={boxRef} tabIndex={-1}
        role="dialog" aria-modal="true" aria-label="Abrir no celular"
        style={{ maxWidth: 420, maxHeight: '90vh', overflowY: 'auto' }}
        onClick={e => e.stopPropagation()}
      >
        <div className="confirm-title"><Icon name="phone" /> Abrir no celular</div>

        {err && <div className="confirm-msg" style={{ color: 'var(--red, #f87171)' }}>{err}</div>}
        {!data && !err && <div className="confirm-msg">Detectando…</div>}

        {data && data.mode === 'login' && data.available !== false && (
          <PairQr />
        )}

        {data && main && data.mode !== 'login' && (
          <div style={{ textAlign: 'center' }}>
            <div style={{ display: 'inline-block' }}><Qr text={main} size={220} /></div>
            <div style={{ fontSize: 12, color: 'var(--muted)', margin: '8px 0 4px' }}>
              {data.public ? 'Endereço público' : data.https ? 'HTTPS do Tailscale (microfone liberado)' : 'Tailscale (funciona de qualquer lugar)'}
            </div>
            <code style={{ fontSize: 12, wordBreak: 'break-all', display: 'block', marginBottom: 8 }}>{mask(main)}</code>
            <CopyBtn text={main} />
            <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 8 }}>
              {data.mode === 'login'
                ? 'No celular, faça login com seu e-mail e senha.'
                : data.token_included
                  ? 'O link contém seu token de acesso — não compartilhe.'
                  : 'Token oculto no servidor: abra o link do PC (claude_web_url.txt).'}
            </div>
          </div>
        )}

        {noTs && data.mode !== 'login' && (
          <div className="confirm-msg" style={{ borderLeft: '3px solid #f59e0b', paddingLeft: 10 }}>
            <b>Tailscale não detectado neste computador.</b>
            {'\n'}Instale e ligue o Tailscale no PC e no celular (mesma conta) e toque em “Atualizar”.
          </div>
        )}

        {data && !data.public && data.mode !== 'login' && (
          <>
            {data.https && <SmallLink title="Alternativa em HTTP (Tailscale)" url={data.tailscale} warn={micWarn} />}
            <SmallLink title="Rede de casa (mesmo Wi-Fi)" url={data.lan} warn={micWarn} />
            <SmallLink title="Neste computador" url={data.local} />
          </>
        )}

        <div className="confirm-actions" style={{ marginTop: 16 }}>
          <button className="confirm-btn" onClick={load} disabled={loading}>
            {loading ? 'Atualizando…' : <><Icon name="refresh" />{" Atualizar"}</>}
          </button>
          <button className="confirm-btn confirm-btn--primary" onClick={() => setOpen(false)}>Fechar</button>
        </div>
      </div>
    </div>
  )
}
