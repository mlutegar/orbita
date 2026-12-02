import React, { useState, useEffect, useRef, useCallback } from 'react'
import { api, apiFetch } from '../../api'
import Icon from '../Icon'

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
    <div id="settings-claude-auth" className="st-card st-auth">
      {/* cabeçalho */}
      <div className="st-auth-head">
        <Icon name="key" size="lg" />
        <span className="st-card-title st-auth-title">Autenticação Anthropic</span>
        {loggedIn === true && (
          <span className="st-badge st-badge--ok st-auth-badge">
            <Icon name="done" /> Logado
          </span>
        )}
        {loggedIn === false && (
          <span className="st-badge st-badge--err st-auth-badge">
            <Icon name="warn" /> Não autenticado
          </span>
        )}
        {loggedIn === null && status === 'checking' && (
          <span style={{ marginLeft: 'auto', color: 'var(--muted)', fontSize: 12 }}>verificando…</span>
        )}
        {loggedIn === null && status !== 'checking' && authInfo.checked && (
          <span className="st-badge st-badge--warn st-auth-badge">
            {authInfo.found ? <><Icon name="help" />{" Não foi possível verificar"}</> : <><Icon name="warn" />{" Claude Code não encontrado"}</>}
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

      {/* ── seletor de modo (quando idle e não logado) ─────────────────── */}
      {!isRunning && status !== 'success' && mode === null && !loggedIn && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <button onClick={() => { setMode('apikey'); setStatus('idle'); setErrMsg(null) }}
            className="st-btn st-btn--primary">
            <Icon name="key" /> Usar API Key (console.anthropic.com)
          </button>
          <button onClick={() => { setMode('oauth'); handleOAuthStart() }}
            className="st-btn st-btn--primary">
            <Icon name="globe" /> Fazer login com a conta Anthropic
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
              className="txt" style={{ flex: 1, fontFamily: 'monospace' }}
            />
            <button onClick={() => setApiKeyVisible(v => !v)}
              className="st-btn">
              {apiKeyVisible ? <Icon name="eye-off" /> : <Icon name="eye" />}
            </button>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button onClick={handleSaveApiKey} disabled={saving || !apiKey.trim()}
              style={btnStyle('#166534', saving || !apiKey.trim())}>
              {saving ? 'Salvando…' : <><Icon name="drive" />{" Salvar e Autenticar"}</>}
            </button>
            <button onClick={() => { setMode(null); setApiKey(''); setErrMsg(null) }}
              className="st-btn">
              Cancelar
            </button>
          </div>
        </div>
      )}

      {/* ── modo OAuth: aguardando URL ─────────────────────────────────── */}
      {mode === 'oauth' && status === 'waiting' && !loginUrl && (
        <div style={{ color: 'var(--muted)', fontSize: 13, marginBottom: 10 }}>
          <Icon name="working" /> Gerando link de autorização…
        </div>
      )}

      {/* ── modo OAuth: URL disponível ─────────────────────────────────── */}
      {mode === 'oauth' && loginUrl && (
        <div className="st-note st-note--warn">
          <div style={{ color: 'var(--t-amber2)', fontWeight: 700, fontSize: 13, marginBottom: 8 }}>
            <Icon name="link" /> Abra este link para autorizar:
          </div>
          <div style={{ wordBreak: 'break-all', fontSize: 12, color: 'var(--t-amber)',
            background: 'var(--amber-dim)', borderRadius: 6, padding: '8px 10px',
            marginBottom: 10, fontFamily: 'monospace' }}>
            {loginUrl}
          </div>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
            <button onClick={() => window.open(loginUrl, '_blank')}
              className="st-btn st-btn--primary">
              <Icon name="globe" /> Abrir no navegador
            </button>
            <button onClick={handleCopy}
              className={'st-btn' + (copied ? ' st-btn--ok' : '')}>
              {copied ? <><Icon name="check" />{" Copiado"}</> : <><Icon name="copy" />{" Copiar"}</>}
            </button>
          </div>
          {/* campo para colar o código */}
          <div style={{ color: 'var(--t-amber2)', fontSize: 13, fontWeight: 600, marginBottom: 6 }}>
            Após autorizar, cole o código que aparecer na página:
          </div>
          {codeSent ? (
            <div style={{ color: '#a3a3a3', fontSize: 13, padding: '10px 0', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Icon name="working" />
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
                className="txt" style={{ flex: 1, fontFamily: 'monospace' }}
              />
              <button onClick={handleSubmitCode} disabled={!oauthCode.trim()}
                style={btnStyle('#166534', !oauthCode.trim())}>
                <Icon name="check" /> OK
              </button>
            </div>
          )}
        </div>
      )}

      {/* ── aguardando resultado após código ──────────────────────────── */}
      {mode === 'oauth' && status === 'waiting' && loginUrl && !oauthCode && (
        <div style={{ color: '#a3a3a3', fontSize: 12, marginTop: -4, marginBottom: 8 }}>
          <Icon name="working" /> Aguardando confirmação…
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
          <button onClick={handleCancel} className="st-btn">Cancelar</button>
        )}
        <button onClick={checkAuth} className="st-btn st-btn--sm">
          <Icon name="refresh" /> Verificar status
        </button>
        {(loggedIn || status === 'error') && mode === null && (
          <button onClick={() => { setMode(null); setStatus('idle'); setErrMsg(null) }}
            className="st-btn st-btn--sm">
            Trocar conta
          </button>
        )}
      </div>
    </div>
  )
}

