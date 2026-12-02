import React, { useState, useEffect, useRef, useCallback } from 'react'
import { api, apiFetch } from '../../api'
import Icon from '../Icon'

/**
 * Painel de autenticação OpenAI/Codex.
 * Dois modos:
 *   - Device Auth: abre https://auth.openai.com/codex/device, entra com conta ChatGPT,
 *                  digita o código exibido aqui → processo confirma automaticamente
 *   - API Key:     cola OPENAI_API_KEY de platform.openai.com
 */
export default function CodexLoginPanel() {
  const [loggedIn, setLoggedIn]     = useState(null)
  const [authDetail, setAuthDetail] = useState('')
  const [mode, setMode]             = useState(null)     // null | 'device' | 'apikey'
  const [status, setStatus]         = useState('idle')   // idle|checking|waiting|success|error
  const [loginUrl, setLoginUrl]     = useState(null)
  const [deviceCode, setDeviceCode] = useState(null)     // ex: "PKBJ-XMKKG"
  const [apiKey, setApiKey]         = useState('')
  const [apiKeyVisible, setApiKeyVisible] = useState(false)
  const [errMsg, setErrMsg]         = useState(null)
  const [copied, setCopied]         = useState(false)
  const [codeCopied, setCodeCopied] = useState(false)
  const [saving, setSaving]         = useState(false)
  const esRef = useRef(null)

  // ── verifica auth atual ────────────────────────────────────────────────
  const checkAuth = useCallback(() => {
    setStatus('checking')
    apiFetch('/api/codex-login/check')
      .then(r => r.json())
      .then(d => {
        setLoggedIn(d.logged_in)
        setAuthDetail(d.detail || '')
        setStatus('idle')
      })
      .catch(() => setStatus('idle'))
  }, [])

  useEffect(() => { checkAuth() }, [checkAuth])

  // ── SSE device auth ────────────────────────────────────────────────────
  function openStream() {
    if (esRef.current) esRef.current.close()
    const params = new URLSearchParams(window.location.search)
    const t = params.get('t') || localStorage.getItem('cw_token') || ''
    const es = new EventSource(`/api/codex-login/status?t=${encodeURIComponent(t)}`)
    esRef.current = es
    es.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.event === 'url')     { setLoginUrl(msg.url) }
        if (msg.event === 'code')    { setDeviceCode(msg.code); setStatus('waiting') }
        if (msg.event === 'success') {
          setStatus('success'); setLoggedIn(true); setMode(null)
          es.close(); setTimeout(checkAuth, 800)
        }
        if (msg.event === 'error')   { setErrMsg(msg.msg); setStatus('error'); es.close() }
      } catch {}
    }
    es.onerror = () => { setErrMsg('Conexão perdida com o servidor.'); setStatus('error'); es.close() }
  }

  async function handleDeviceStart() {
    setLoginUrl(null); setDeviceCode(null); setErrMsg(null)
    setStatus('waiting')
    try {
      await api('/api/codex-login/start', {})
      openStream()
    } catch { setErrMsg('Falha ao iniciar login.'); setStatus('error') }
  }

  async function handleCancel() {
    if (esRef.current) esRef.current.close()
    await api('/api/codex-login/cancel', {})
    setStatus('idle'); setMode(null)
    setLoginUrl(null); setDeviceCode(null); setErrMsg(null)
  }

  // ── API Key ────────────────────────────────────────────────────────────
  async function handleSaveApiKey() {
    if (!apiKey.trim()) return
    setSaving(true); setErrMsg(null)
    try {
      const r = await api('/api/codex-login/set-key', { api_key: apiKey.trim() })
      const d = await r.json()
      if (d.ok) { setStatus('success'); setLoggedIn(true); setMode(null); setTimeout(checkAuth, 800) }
      else       { setErrMsg(d.error || 'Erro ao salvar.'); setStatus('error') }
    } catch { setErrMsg('Falha ao salvar API key.'); setStatus('error') }
    finally   { setSaving(false) }
  }

  function copyUrl()  { navigator.clipboard.writeText(loginUrl).then(()  => { setCopied(true);     setTimeout(() => setCopied(false), 2000) }) }
  function copyCode() { navigator.clipboard.writeText(deviceCode).then(() => { setCodeCopied(true); setTimeout(() => setCodeCopied(false), 2000) }) }

  const isRunning = status === 'waiting'

  return (
    <div id="settings-codex-auth" className="st-card st-auth">
      {/* cabeçalho */}
      <div className="st-auth-head">
        <Icon name="bot" size="lg" />
        <span className="st-card-title st-auth-title">Autenticação OpenAI (Codex)</span>
        {loggedIn === true  && <Badge green><Icon name="done" /> Logado</Badge>}
        {loggedIn === false && <Badge red><Icon name="warn" /> Não autenticado</Badge>}
        {loggedIn === null && status === 'checking' &&
          <span style={{ marginLeft: 'auto', color: 'var(--muted)', fontSize: 12 }}>verificando…</span>}
      </div>

      {authDetail && loggedIn && (
        <div style={{ color: 'var(--muted)', fontSize: 12, marginBottom: 12 }}>{authDetail}</div>
      )}

      {/* sucesso */}
      {status === 'success' && (
        <div className="st-note st-note--ok">
          <Icon name="done" /> Login realizado com sucesso!
        </div>
      )}

      {/* erro */}
      {status === 'error' && errMsg && (
        <div className="st-note st-note--err">
          <Icon name="error" /> {errMsg}
        </div>
      )}

      {/* seletor de modo */}
      {!isRunning && status !== 'success' && mode === null && !loggedIn && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <button onClick={() => { setMode('device'); handleDeviceStart() }} className="st-btn st-btn--primary">
            <Icon name="globe" /> Login com conta ChatGPT (Device Auth)
          </button>
          <button onClick={() => { setMode('apikey'); setStatus('idle'); setErrMsg(null) }} className="st-btn st-btn--primary">
            <Icon name="key" /> Usar API Key (platform.openai.com)
          </button>
        </div>
      )}

      {/* ── Device Auth ─────────────────────────────────────────────── */}
      {mode === 'device' && status === 'waiting' && !deviceCode && (
        <div style={{ color: 'var(--muted)', fontSize: 13 }}><Icon name="working" /> Gerando código de autorização…</div>
      )}

      {mode === 'device' && deviceCode && (
        <div className="st-note st-note--info">

          {/* URL */}
          {loginUrl && (
            <>
              <div style={{ color: 'var(--t-violet)', fontWeight: 700, fontSize: 13, marginBottom: 8 }}>
                1. Abra este link no navegador:
              </div>
              <div style={{ fontSize: 12, color: 'var(--t-violet)', background: 'var(--purple-dim)',
                borderRadius: 6, padding: '6px 10px', marginBottom: 10, fontFamily: 'monospace',
                wordBreak: 'break-all' }}>
                {loginUrl}
              </div>
              <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
                <button onClick={() => window.open(loginUrl, '_blank')} className="st-btn st-btn--primary">
                  <Icon name="globe" /> Abrir
                </button>
                <button onClick={copyUrl} className={'st-btn' + (copied ? ' st-btn--ok' : '')}>
                  {copied ? <><Icon name="check" />{" Copiado"}</> : <><Icon name="copy" />{" Copiar link"}</>}
                </button>
              </div>
            </>
          )}

          {/* Código */}
          <div style={{ color: 'var(--t-violet)', fontWeight: 700, fontSize: 13, marginBottom: 8 }}>
            2. Digite este código na página:
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 10 }}>
            <div style={{
              fontSize: 28, fontWeight: 900, letterSpacing: 6,
              color: '#fff', fontFamily: 'monospace',
              background: 'var(--purple-dim)', borderRadius: 8, padding: '10px 20px',
            }}>
              {deviceCode}
            </div>
            <button onClick={copyCode} className={'st-btn' + (codeCopied ? ' st-btn--ok' : '')}>
              {codeCopied ? <Icon name="check" /> : <Icon name="copy" />}
            </button>
          </div>
          <div style={{ color: '#818cf8', fontSize: 12 }}>
            <Icon name="working" /> Aguardando autorização… (o app detecta automaticamente quando você confirmar)
          </div>
        </div>
      )}

      {/* ── API Key ─────────────────────────────────────────────────── */}
      {mode === 'apikey' && status !== 'success' && (
        <div>
          <div style={{ color: 'var(--muted)', fontSize: 12, marginBottom: 8 }}>
            Gere sua chave em{' '}
            <a href="https://platform.openai.com/api-keys" target="_blank"
              rel="noreferrer" style={{ color: 'var(--t-blue)' }}>
              platform.openai.com → API Keys
            </a>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 10 }}>
            <input
              type={apiKeyVisible ? 'text' : 'password'}
              value={apiKey}
              onChange={e => setApiKey(e.target.value)}
              placeholder="sk-proj-..."
              className="txt" style={{ flex: 1, fontFamily: 'monospace' }}
            />
            <button onClick={() => setApiKeyVisible(v => !v)}
              className="st-btn">
              {apiKeyVisible ? <Icon name="eye-off" /> : <Icon name="eye" />}
            </button>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button onClick={handleSaveApiKey} disabled={saving || !apiKey.trim()}
              style={btn('#166534', saving || !apiKey.trim())}>
              {saving ? 'Salvando…' : <><Icon name="drive" />{" Salvar e Autenticar"}</>}
            </button>
            <button onClick={() => { setMode(null); setApiKey(''); setErrMsg(null) }} className="st-btn">
              Cancelar
            </button>
          </div>
        </div>
      )}

      {/* botões de controle */}
      <div style={{ display: 'flex', gap: 8, marginTop: mode ? 10 : 0 }}>
        {isRunning && (
          <button onClick={handleCancel} className="st-btn">Cancelar</button>
        )}
        <button onClick={checkAuth} className="st-btn st-btn--sm">
          <Icon name="refresh" /> Verificar
        </button>
        {loggedIn && mode === null && (
          <button onClick={() => { setLoggedIn(false); setMode(null) }}
            className="st-btn st-btn--sm">
            Trocar conta
          </button>
        )}
      </div>
    </div>
  )
}

function Badge({ green, children }) {
  return <span className={'st-badge st-auth-badge ' + (green ? 'st-badge--ok' : 'st-badge--err')}>{children}</span>
}

