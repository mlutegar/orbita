import React, { useState, useEffect, useRef, useCallback } from 'react'
import { api, apiFetch } from '../../api'

/**
 * Painel de autenticação Anthropic.
 * Dois modos:
 *   - API Key: cola a chave de console.anthropic.com → salva no servidor
 *   - OAuth:   inicia `claude auth login --console` → mostra URL → usuário cola código
 */
export default function ClaudeLoginPanel() {
  const [loggedIn, setLoggedIn]       = useState(null)   // null=desconhecido
  const [authDetail, setAuthDetail]   = useState('')
  const [authInfo, setAuthInfo]       = useState({ checked: false, found: true, path: '', next: '' })
  const [mode, setMode]               = useState(null)    // null | 'apikey' | 'oauth'
  const [status, setStatus]           = useState('idle')  // idle|checking|waiting|awaiting_code|success|error
  const [loginUrl, setLoginUrl]       = useState(null)
  const [oauthCode, setOauthCode]     = useState('')
  const [codeSent, setCodeSent]       = useState(false)
  const [apiKey, setApiKey]           = useState('')
  const [apiKeyVisible, setApiKeyVisible] = useState(false)
  const [logLines, setLogLines]       = useState([])
  const [errMsg, setErrMsg]           = useState(null)
  const [copied, setCopied]           = useState(false)
  const [saving, setSaving]           = useState(false)
  const esRef = useRef(null)

  // ── verifica auth atual ────────────────────────────────────────────────
  const checkAuth = useCallback(() => {
    setStatus('checking')
    apiFetch('/api/claude-login/check')
      .then(r => r.json())
      .then(d => {
        // true = logado · false = o Claude Code disse que NÃO está · null = não deu para saber
        setLoggedIn(d.logged_in === undefined ? null : d.logged_in)
        setAuthDetail(d.detail || '')
        setAuthInfo({ checked: true, found: d.found !== false, path: d.path || '', next: d.next_step || '' })
        setStatus('idle')
      })
      .catch(() => {
        setLoggedIn(null)
        setAuthDetail('Sem resposta do Órbita ao verificar.')
        setAuthInfo({ checked: true, found: true, path: '', next: '' })
        setStatus('idle')
      })
  }, [])

  useEffect(() => { checkAuth() }, [checkAuth])

  // ── fluxo OAuth ────────────────────────────────────────────────────────
  function openStream() {
    if (esRef.current) esRef.current.close()
    const params = new URLSearchParams(window.location.search)
    const t = params.get('t') || localStorage.getItem('cw_token') || ''
    const es = new EventSource(`/api/claude-login/status?t=${encodeURIComponent(t)}`)
    esRef.current = es
    es.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.event === 'url') {
          setLoginUrl(msg.url)
          setStatus('waiting')
        } else if (msg.event === 'awaiting_code') {
          setStatus('awaiting_code')
        } else if (msg.event === 'success') {
          setStatus('success')
          setLoggedIn(true)
          setMode(null)
          es.close()
          setTimeout(checkAuth, 1000)
        } else if (msg.event === 'error') {
          setErrMsg(msg.msg)
          setStatus('error')
          es.close()
        } else if (msg.event === 'line') {
          setLogLines(l => [...l.slice(-15), msg.text])
        }
      } catch {}
    }
    es.onerror = () => {
      setErrMsg('Conexão com o servidor perdida.')
      setStatus('error')
      es.close()
    }
  }

  async function handleOAuthStart() {
    setLoginUrl(null); setLogLines([]); setErrMsg(null); setOauthCode(''); setCodeSent(false)
    setStatus('waiting')
    try {
      await api('/api/claude-login/start', {})
      openStream()
    } catch {
      setErrMsg('Falha ao iniciar processo de login.')
      setStatus('error')
    }
  }

  async function handleSubmitCode() {
    if (!oauthCode.trim() || codeSent) return
    setCodeSent(true)
    try {
      await api('/api/claude-login/submit-code', { code: oauthCode.trim() })
      setStatus('waiting')
    } catch {
      setErrMsg('Falha ao enviar código.')
      setStatus('error')
      setCodeSent(false)
    }
  }

  async function handleCancel() {
    if (esRef.current) esRef.current.close()
    await api('/api/claude-login/cancel', {})
    setStatus('idle'); setMode(null)
    setLoginUrl(null); setLogLines([]); setErrMsg(null); setOauthCode(''); setCodeSent(false)
  }

  // ── fluxo API Key ──────────────────────────────────────────────────────
  async function handleSaveApiKey() {
    if (!apiKey.trim()) return
    setSaving(true); setErrMsg(null)
    try {
      const r = await api('/api/claude-login/set-key', { api_key: apiKey.trim() })
      const d = await r.json()
      if (d.ok) {
        setStatus('success'); setLoggedIn(true); setMode(null)
        setTimeout(checkAuth, 1000)
      } else {
        setErrMsg(d.error || 'Erro ao salvar chave.')
        setStatus('error')
      }
    } catch {
      setErrMsg('Falha ao salvar API key.')
      setStatus('error')
    } finally {
      setSaving(false)
    }
  }

  function handleCopy() {
    if (!loginUrl) return
    navigator.clipboard.writeText(loginUrl).then(() => {
      setCopied(true); setTimeout(() => setCopied(false), 2000)
    })
  }

  const isRunning = ['waiting', 'awaiting_code'].includes(status)

  // ── render ─────────────────────────────────────────────────────────────
  return (
    <div id="settings-claude-auth" style={{
      background: 'var(--surface2)', borderRadius: 12,
      padding: 16, marginBottom: 20, scrollMarginTop: 8,
    }}>
      {/* cabeçalho */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
        <span style={{ fontSize: 20 }}>🔑</span>
        <span style={{ fontWeight: 700, fontSize: 15 }}>Autenticação Anthropic</span>
        {loggedIn === true && (
          <span style={{ marginLeft: 'auto', background: '#166534', color: 'var(--t-green2)',
            borderRadius: 6, padding: '2px 10px', fontSize: 12, fontWeight: 600 }}>
            ✅ Logado
          </span>
        )}
        {loggedIn === false && (
          <span style={{ marginLeft: 'auto', background: 'var(--red-dim)', color: 'var(--t-red2)',
            borderRadius: 6, padding: '2px 10px', fontSize: 12, fontWeight: 600 }}>
            ⚠️ Não autenticado
          </span>
        )}
        {loggedIn === null && status === 'checking' && (
          <span style={{ marginLeft: 'auto', color: 'var(--muted)', fontSize: 12 }}>verificando…</span>
        )}
        {loggedIn === null && status !== 'checking' && authInfo.checked && (
          <span style={{ marginLeft: 'auto', background: 'var(--amber-dim)', color: 'var(--t-amber2)',
            borderRadius: 6, padding: '2px 10px', fontSize: 12, fontWeight: 600 }}>
            {authInfo.found ? '❓ Não foi possível verificar' : '⚠️ Claude Code não encontrado'}
          </span>
        )}
      </div>

      {authDetail && loggedIn && (
        <div style={{ color: 'var(--muted)', fontSize: 12, marginBottom: 12 }}>{authDetail}</div>
      )}
      {loggedIn === null && authInfo.checked && status !== 'checking' && (
        <div style={{ color: 'var(--t-amber2)', fontSize: 13, marginBottom: 12 }}>
          {authDetail}{authInfo.next ? ` ${authInfo.next}` : ''}
          {authInfo.found && ' Isso não quer dizer que você está deslogado — toque em “Verificar status” para tentar de novo.'}
        </div>
      )}
      {loggedIn === false && (
        <div style={{ color: 'var(--t-red2)', fontSize: 13, marginBottom: 12 }}>
          O Claude Code{authInfo.path ? <> (<code>{authInfo.path}</code>)</> : ''} informou que você não está logado.
          Use “Fazer login” abaixo.
        </div>
      )}

      {/* sucesso */}
      {status === 'success' && (
        <div style={{ background: 'var(--green-dim)', border: '1px solid #166534',
          borderRadius: 10, padding: 12, marginBottom: 12,
          color: 'var(--t-green2)', fontWeight: 600, fontSize: 14 }}>
          ✅ Login realizado com sucesso!
        </div>
      )}

      {/* erro */}
      {status === 'error' && errMsg && (
        <div style={{ background: 'var(--red-dim)', border: '1px solid #991b1b',
          borderRadius: 10, padding: 12, marginBottom: 12,
          color: 'var(--t-red2)', fontSize: 13 }}>
          ❌ {errMsg}
        </div>
      )}

      {/* ── seletor de modo (quando idle e não logado) ─────────────────── */}
      {!isRunning && status !== 'success' && mode === null && !loggedIn && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <button onClick={() => { setMode('apikey'); setStatus('idle'); setErrMsg(null) }}
            style={btnStyle('#1d4ed8')}>
            🗝️ Usar API Key (console.anthropic.com)
          </button>
          <button onClick={() => { setMode('oauth'); handleOAuthStart() }}
            style={btnStyle('#4f46e5')}>
            🌐 Fazer login com a conta Anthropic
          </button>
        </div>
      )}

      {/* ── modo API Key ───────────────────────────────────────────────── */}
      {mode === 'apikey' && status !== 'success' && (
        <div>
          <div style={{ color: 'var(--muted)', fontSize: 12, marginBottom: 8 }}>
            Gere sua chave em{' '}
            <a href="https://console.anthropic.com/settings/keys" target="_blank"
              rel="noreferrer" style={{ color: 'var(--t-blue)' }}>
              console.anthropic.com → Settings → API Keys
            </a>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 10 }}>
            <input
              type={apiKeyVisible ? 'text' : 'password'}
              value={apiKey}
              onChange={e => setApiKey(e.target.value)}
              placeholder="sk-ant-api03-..."
              style={{
                flex: 1, background: 'var(--card2)', color: '#fff', border: '1px solid #374151',
                borderRadius: 8, padding: '10px 12px', fontSize: 13, fontFamily: 'monospace',
              }}
            />
            <button onClick={() => setApiKeyVisible(v => !v)}
              style={{ background: 'var(--gray)', color: '#9ca3af', border: 'none',
                borderRadius: 8, padding: '10px 12px', cursor: 'pointer', fontSize: 14 }}>
              {apiKeyVisible ? '🙈' : '👁️'}
            </button>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button onClick={handleSaveApiKey} disabled={saving || !apiKey.trim()}
              style={btnStyle('#166534', saving || !apiKey.trim())}>
              {saving ? 'Salvando…' : '💾 Salvar e Autenticar'}
            </button>
            <button onClick={() => { setMode(null); setApiKey(''); setErrMsg(null) }}
              style={btnStyle('#374151')}>
              Cancelar
            </button>
          </div>
        </div>
      )}

      {/* ── modo OAuth: aguardando URL ─────────────────────────────────── */}
      {mode === 'oauth' && status === 'waiting' && !loginUrl && (
        <div style={{ color: 'var(--muted)', fontSize: 13, marginBottom: 10 }}>
          ⏳ Gerando link de autorização…
        </div>
      )}

      {/* ── modo OAuth: URL disponível ─────────────────────────────────── */}
      {mode === 'oauth' && loginUrl && (
        <div style={{ background: 'var(--amber-dim)', border: '1px solid #92400e',
          borderRadius: 10, padding: 14, marginBottom: 12 }}>
          <div style={{ color: 'var(--t-amber2)', fontWeight: 700, fontSize: 13, marginBottom: 8 }}>
            🔗 Abra este link para autorizar:
          </div>
          <div style={{ wordBreak: 'break-all', fontSize: 12, color: 'var(--t-amber)',
            background: 'var(--amber-dim)', borderRadius: 6, padding: '8px 10px',
            marginBottom: 10, fontFamily: 'monospace' }}>
            {loginUrl}
          </div>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
            <button onClick={() => window.open(loginUrl, '_blank')}
              style={btnStyle('#d97706')}>
              🌐 Abrir no navegador
            </button>
            <button onClick={handleCopy}
              style={btnStyle(copied ? '#166534' : '#374151')}>
              {copied ? '✓ Copiado' : '📋 Copiar'}
            </button>
          </div>
          {/* campo para colar o código */}
          <div style={{ color: 'var(--t-amber2)', fontSize: 13, fontWeight: 600, marginBottom: 6 }}>
            Após autorizar, cole o código que aparecer na página:
          </div>
          {codeSent ? (
            <div style={{ color: '#a3a3a3', fontSize: 13, padding: '10px 0', display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ animation: 'spin 1s linear infinite', display: 'inline-block' }}>⏳</span>
              Código enviado — aguardando confirmação do servidor…
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 8 }}>
              <input
                type="text"
                value={oauthCode}
                onChange={e => setOauthCode(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && handleSubmitCode()}
                placeholder="Cole o código aqui…"
                autoFocus
                style={{
                  flex: 1, background: 'var(--card2)', color: '#fff',
                  border: '1px solid #92400e', borderRadius: 8,
                  padding: '10px 12px', fontSize: 13, fontFamily: 'monospace',
                }}
              />
              <button onClick={handleSubmitCode} disabled={!oauthCode.trim()}
                style={btnStyle('#166534', !oauthCode.trim())}>
                ✓ OK
              </button>
            </div>
          )}
        </div>
      )}

      {/* ── aguardando resultado após código ──────────────────────────── */}
      {mode === 'oauth' && status === 'waiting' && loginUrl && !oauthCode && (
        <div style={{ color: '#a3a3a3', fontSize: 12, marginTop: -4, marginBottom: 8 }}>
          ⏳ Aguardando confirmação…
        </div>
      )}

      {/* log de saída — só antes de enviar o código */}
      {logLines.length > 0 && !codeSent && (
        <div style={{ background: 'var(--card2)', borderRadius: 6, padding: '6px 10px',
          marginBottom: 10, maxHeight: 80, overflowY: 'auto' }}>
          {logLines.map((l, i) => (
            <div key={i} style={{ fontSize: 11, color: '#6b7280', fontFamily: 'monospace' }}>{l}</div>
          ))}
        </div>
      )}

      {/* botões de controle */}
      <div style={{ display: 'flex', gap: 8, marginTop: mode ? 8 : 0 }}>
        {isRunning && (
          <button onClick={handleCancel} style={btnStyle('#374151')}>Cancelar</button>
        )}
        <button onClick={checkAuth} style={{ ...btnStyle('#374151'), opacity: 0.7, fontSize: 12 }}>
          🔄 Verificar status
        </button>
        {(loggedIn || status === 'error') && mode === null && (
          <button onClick={() => { setMode(null); setStatus('idle'); setErrMsg(null) }}
            style={{ ...btnStyle('#374151'), opacity: 0.7, fontSize: 12 }}>
            Trocar conta
          </button>
        )}
      </div>
    </div>
  )
}

function btnStyle(bg, disabled = false) {
  return {
    flex: 1, background: bg, color: '#fff', border: 'none',
    borderRadius: 8, padding: '11px 0', fontWeight: 700,
    fontSize: 14, cursor: disabled ? 'not-allowed' : 'pointer',
    opacity: disabled ? 0.45 : 1,
  }
}
