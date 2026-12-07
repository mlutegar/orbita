import React, { useState, useEffect, useRef, useCallback } from 'react'
import { api, apiFetch } from '../../api'
import { useUiActions } from '../../context/UiActionsContext'
import Icon from '../Icon'

/**
 * Brain-P1 — Autenticação Anthropic (conta Claude ou API key).
 *
 * Toda a regra mora no servidor (cw/anthropic_auth.py); aqui só se mostra o estado real e se
 * dispara ações oficiais. Nunca se guarda chave/URL/código fora do estado local do React, e a
 * URL de autorização só chega para quem iniciou o login.
 *
 *   Conta Claude → `claude auth login --claudeai` (assinatura). Link oficial + código colado.
 *   API key      → validada na Anthropic ANTES de salvar; pode gerar cobrança à parte.
 */

const STATE_LABEL = {
  not_configured:  ['Não configurado',        'st-badge',          'help'],
  disconnected:    ['Desconectado',           'st-badge st-badge--err', 'warn'],
  session_expired: ['Sessão expirada',        'st-badge st-badge--err', 'warn'],
  authenticated:   ['Autenticado',            'st-badge st-badge--ok',  'done'],
  divergent:       ['Configuração divergente', 'st-badge st-badge--warn', 'warn'],
  inconclusive:    ['Validação inconclusiva', 'st-badge st-badge--warn', 'help'],
  error:           ['Erro',                   'st-badge st-badge--err', 'error'],
  checking:        ['Verificando',            'st-badge',          'working'],
  awaiting:        ['Aguardando autenticação', 'st-badge st-badge--warn', 'working'],
  authenticating:  ['Autenticando',           'st-badge st-badge--warn', 'working'],
}

const METHOD_LABEL = { claude_ai: 'Conta Claude (assinatura)', api_key: 'Anthropic API key (cobrança por uso)' }
const CLI_METHOD_LABEL = { 'claude.ai': 'conta Claude', api_key: 'API key', oauth_token: 'token OAuth', none: 'nenhum' }

function fmtTime(ts) {
  if (!ts) return ''
  try { return new Date(ts * 1000).toLocaleTimeString() } catch { return '' }
}

export default function ClaudeLoginPanel() {
  const { invoke } = useUiActions()
  const [data, setData]       = useState(null)      // resposta de /check
  const [loading, setLoading] = useState(true)
  const [login, setLogin]     = useState(null)      // progresso do login (dono)
  const [mode, setMode]       = useState(null)      // null | 'apikey'
  const [apiKey, setApiKey]   = useState('')
  const [keyVisible, setKeyVisible] = useState(false)
  const [code, setCode]       = useState('')
  const [msg, setMsg]         = useState(null)      // { kind: 'ok'|'err'|'warn', text }
  const [busy, setBusy]       = useState(false)
  const [copied, setCopied]   = useState(false)
  const mounted = useRef(true)

  useEffect(() => () => { mounted.current = false }, [])

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const r = await apiFetch('/api/claude-login/check')
      const d = await r.json()
      if (!mounted.current) return
      if (r.ok) { setData(d); setLogin(d.login || null) }
      else setMsg({ kind: 'err', text: d.error || 'Não foi possível verificar.' })
    } catch {
      if (mounted.current) setMsg({ kind: 'err', text: 'Sem resposta do Órbita ao verificar.' })
    } finally {
      if (mounted.current) setLoading(false)
    }
  }, [])

  useEffect(() => { refresh() }, [refresh])

  // Enquanto há login ativo, acompanha o progresso (polling curto; sem token na URL de SSE).
  const active = !!login?.active
  useEffect(() => {
    if (!active) return undefined
    const id = setInterval(async () => {
      try {
        const r = await apiFetch('/api/claude-login/state')
        const d = await r.json()
        if (!mounted.current) return
        setLogin(d)
        if (!d.active) {
          if (d.state === 'success') setMsg({ kind: 'ok', text: 'Conta Claude autenticada e verificada.' })
          else if (d.state === 'cancelled') setMsg({ kind: 'warn', text: 'Autenticação cancelada. Nada foi alterado.' })
          else setMsg({ kind: 'err', text: d.error || 'A autenticação não foi concluída.' })
          setCode('')
          refresh()
        }
      } catch { /* tenta de novo no próximo tick */ }
    }, 1500)
    return () => clearInterval(id)
  }, [active, refresh])

  async function post(path, body, opts = {}) {
    setBusy(true)
    try {
      const r = await api(path, body || {}, { noRetry: true, ...opts })
      let d = {}
      try { d = await r.json() } catch { /* corpo vazio */ }
      return { ok: r.ok, status: r.status, d }
    } catch {
      return { ok: false, status: 0, d: { error: 'Sem resposta do Órbita.' } }
    } finally {
      if (mounted.current) setBusy(false)
    }
  }

  async function startLogin(kind) {
    setMsg(null); setMode(null)
    const { ok, d } = await post('/api/claude-login/start', { kind, confirm: kind === 'switch' ? true : undefined })
    if (ok) setLogin(d)
    else setMsg({ kind: 'err', text: d.error || 'Não foi possível iniciar a autenticação.' })
  }

  async function handleSwitch() {
    const lines = []
    const cur = data?.account ? `${data.account}${data.plan ? ` (plano ${data.plan})` : ''}` : 'a conta atual'
    lines.push(`Sessão atual: ${cur}, método ${CLI_METHOD_LABEL[data?.cli_auth_method] || data?.cli_auth_method || 'desconhecido'}.`)
    lines.push(data?.shared_profile
      ? 'ATENÇÃO: esta sessão é compartilhada com o Claude Code instalado neste computador (pasta ~/.claude). Outros aplicativos que usam o Claude Code também passarão para a nova conta.'
      : 'Esta sessão é usada só pelo Órbita (perfil próprio).')
    lines.push(`Serviços do Órbita afetados: ${(data?.affects || []).join(', ')}.`)
    lines.push('A conta atual só é substituída quando a nova autenticação terminar. Se você cancelar, nada muda. Abas já abertas podem precisar ser reabertas para usar a nova conta.')
    lines.push('Dica: se o seu navegador já está logado em outra conta no claude.ai, troque de conta na página de autorização.')
    const ok = await invoke('confirm', { title: 'Trocar conta Claude', message: lines.join('\n\n'), confirmLabel: 'Trocar conta', danger: true })
    if (ok) startLogin('switch')
  }

  async function handleLogout() {
    const ok = await invoke('confirm', {
      title: 'Sair da conta Claude',
      message: `Isto executa "claude auth logout" e encerra a sessão ${data?.shared_profile ? 'compartilhada com o Claude Code deste computador' : 'do Órbita'}.\n\nAbas, gateway e Telegram ficarão sem autenticação até um novo login.`,
      confirmLabel: 'Sair da conta', danger: true,
    })
    if (!ok) return
    const { ok: done, d } = await post('/api/claude-login/logout', { confirm: true })
    setMsg(done ? { kind: 'ok', text: 'Sessão encerrada.' } : { kind: 'err', text: d.error || 'Não foi possível sair.' })
    refresh()
  }

  async function handleCancel() {
    const { d } = await post('/api/claude-login/cancel', { session_id: login?.session_id })
    setLogin(null); setCode('')
    if (d?.cancelled === false) refresh()
    else setMsg({ kind: 'warn', text: 'Autenticação cancelada. Nada foi alterado.' })
    refresh()
  }

  async function handleSubmitCode() {
    const c = code.trim()
    if (!c || login?.code_sent) return
    const { ok, d } = await post('/api/claude-login/submit-code', { session_id: login?.session_id, code: c })
    if (ok) { setLogin(l => ({ ...l, code_sent: true, state: 'authenticating' })); setCode('') }
    else setMsg({ kind: 'err', text: d.error || 'Falha ao enviar o código.' })
  }

  async function handleSaveKey() {
    const k = apiKey.trim()
    if (!k) return
    setMsg(null)
    const { ok, d } = await post('/api/claude-login/set-key', { api_key: k })
    if (ok) {
      setApiKey(''); setMode(null)
      setMsg({ kind: 'warn', text: `Chave validada e salva. ${d.billing_warning || ''}` })
      refresh()
    } else {
      setMsg({ kind: 'err', text: `${d.error || 'Chave não salva.'}${d.kept_previous ? ' A chave anterior foi mantida.' : ''}` })
    }
  }

  async function handleUseSubscription() {
    const { ok, d } = await post('/api/claude-login/set-method', { method: 'claude_ai' })
    setMsg(ok ? { kind: 'ok', text: 'Método alterado para a conta Claude (assinatura).' } : { kind: 'err', text: d.error })
    refresh()
  }

  async function handleUseKey() {
    const { ok, d } = await post('/api/claude-login/set-method', { method: 'api_key' })
    if (!ok && d.code === 'no_key') { setMode('apikey'); setMsg(null); return }
    setMsg(ok ? { kind: 'warn', text: 'Método alterado para API key: o uso passa a ser cobrado por consumo.' } : { kind: 'err', text: d.error })
    refresh()
  }

  async function handleRemoveKey() {
    const ok = await invoke('confirm', {
      title: 'Remover API key',
      message: 'Remove a chave guardada pelo Órbita. A chave na sua conta da Anthropic não é afetada.',
      confirmLabel: 'Remover', danger: true,
    })
    if (!ok) return
    const { ok: done, d } = await post('/api/claude-login/remove-key', { confirm: true })
    setMsg(done ? { kind: 'ok', text: 'Chave removida.' } : { kind: 'err', text: d.error })
    refresh()
  }

  async function handleProbe() {
    const ok = await invoke('confirm', {
      title: 'Testar com uma chamada real',
      message: 'Isto envia uma mensagem mínima ao modelo e CONSOME uso da sua assinatura (ou crédito da API key). Só confirma se a integração realmente responde.',
      confirmLabel: 'Fazer a chamada',
    })
    if (!ok) return
    const { ok: done, d } = await post('/api/claude-login/probe', { confirm_cost: true }, { timeout: 90000 })
    if (done && d.operational?.ok) setMsg({ kind: 'ok', text: 'O modelo respondeu: integração operacional.' })
    else {
      const k = d.operational?.kind
      const t = { limit: 'Limite de uso atingido.', auth: 'Falha de autenticação.', network: 'Falha de conectividade.' }[k]
      setMsg({ kind: 'err', text: `A chamada real não funcionou${t ? `: ${t}` : '.'}` })
    }
    refresh()
  }

  function handleCopy() {
    if (!login?.url) return
    navigator.clipboard?.writeText(login.url).then(() => { setCopied(true); setTimeout(() => setCopied(false), 2000) })
  }

  // ── derivados ──────────────────────────────────────────────────────────
  const isAdmin = !!data?.is_admin
  let key = data?.state || (loading ? 'checking' : 'error')
  if (login?.active) key = login.state === 'authenticating' || login.state === 'verifying' ? 'authenticating' : 'awaiting'
  else if (loading) key = 'checking'
  const [label, badgeCls, badgeIcon] = STATE_LABEL[key] || STATE_LABEL.error
  const configured = data?.configured_method
  const effective = data?.effective_method
  const authed = data?.state === 'authenticated' || data?.state === 'divergent'
  const pendingLogin = login?.state === 'busy_other'

  return (
    <div id="settings-claude-auth" className="st-card st-auth">
      <div className="st-auth-head">
        <Icon name="key" size="lg" />
        <span className="st-card-title st-auth-title">Autenticação Anthropic</span>
        <span className={`${badgeCls} st-auth-badge`}><Icon name={badgeIcon} /> {label}</span>
      </div>

      {/* resumo: provedor · método · conta · última verificação */}
      {data && (
        <div style={{ fontSize: 13, display: 'grid', gap: 3, marginBottom: 10 }}>
          <div>Provedor: <b>Anthropic</b></div>
          <div>Método configurado: <b>{configured ? METHOD_LABEL[configured] : 'não escolhido'}</b>
            {data.method_source === 'inferido' && ' (inferido)'}</div>
          {data.logged_in === true && (
            <div>Método em uso agora: <b>{CLI_METHOD_LABEL[data.cli_auth_method] || data.cli_auth_method || '—'}</b></div>
          )}
          {isAdmin && data.account && <div>Conta: <b>{data.account}</b>{data.plan ? ` · plano ${data.plan}` : ''}</div>}
          {isAdmin && data.cli?.path && (
            <div style={{ color: 'var(--muted)', fontSize: 12 }}>
              Claude Code das sessões: {data.cli.origin === 'sdk-embutido' ? 'embutido no SDK' : 'externo'}
              {data.cli.version ? ` v${data.cli.version}` : ''}
              {data.shared_profile ? ' · perfil compartilhado com o Claude Code do computador' : ' · perfil próprio do Órbita'}
              {data.cli.external_path ? ` · outro CLI no PATH: v${data.cli.external_version || '?'}` : ''}
            </div>
          )}
          <div style={{ color: 'var(--muted)', fontSize: 12 }}>
            Última verificação: {fmtTime(data.checked_at) || '—'}
            {' · '}Integração operacional: {data.operational?.known ? (data.operational.ok ? 'sim' : `não (${data.operational.kind})`) : 'não testada (credencial presente ≠ operacional)'}
          </div>
        </div>
      )}

      {/* diagnóstico honesto */}
      {data?.state === 'inconclusive' && (
        <div className="st-note st-note--warn">
          Não foi possível confirmar o login ({data.error || 'sem resposta'}). Isso não quer dizer que você esteja deslogado — use “Verificar status”.
        </div>
      )}
      {data?.state === 'error' && (
        <div className="st-note st-note--err">
          <Icon name="error" /> {data.error || 'Erro.'} {data.next_step || ''}
        </div>
      )}
      {data?.state === 'session_expired' && (
        <div className="st-note st-note--warn">A sessão da conta Claude expirou ou foi encerrada. Use “Reconectar”.</div>
      )}
      {data?.state === 'disconnected' && (
        <div className="st-note st-note--warn">Nenhuma conta autenticada para o método escolhido.</div>
      )}
      {(data?.divergences || []).map(dv => (
        <div key={dv.code} className="st-note st-note--warn"><Icon name="warn" /> {dv.message}</div>
      ))}
      {data?.billing_warning && (
        <div className="st-note st-note--warn">
          <Icon name="warn" /> Método API key: cada uso é <b>cobrado por consumo</b>, à parte da assinatura Claude.
        </div>
      )}
      {pendingLogin && (
        <div className="st-note st-note--warn">Há uma autenticação em andamento iniciada por outro usuário.</div>
      )}
      {msg && (
        <div className={`st-note st-note--${msg.kind === 'ok' ? 'ok' : msg.kind === 'warn' ? 'warn' : 'err'}`}>{msg.text}</div>
      )}
      {data && !isAdmin && (
        <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 8 }}>
          Somente o administrador do Órbita pode configurar ou trocar a conta Anthropic.
        </div>
      )}

      {/* ── login em andamento ───────────────────────────────────────── */}
      {isAdmin && login?.active && login.state !== 'busy_other' && (
        <div className="st-note st-note--warn">
          {!login.url ? (
            <div><Icon name="working" /> Gerando o link oficial de autorização…</div>
          ) : (
            <>
              <div style={{ fontWeight: 700, marginBottom: 6 }}><Icon name="link" /> 1. Abra o link e autorize (no seu navegador — pode ser neste aparelho):</div>
              <div style={{ display: 'flex', gap: 8, marginBottom: 10, flexWrap: 'wrap' }}>
                <a className="st-btn st-btn--primary" href={login.url} target="_blank" rel="noopener noreferrer"
                  style={{ textDecoration: 'none' }}><Icon name="globe" /> Abrir página da Anthropic</a>
                <button onClick={handleCopy} className={'st-btn' + (copied ? ' st-btn--ok' : '')}>
                  {copied ? <><Icon name="check" /> Copiado</> : <><Icon name="copy" /> Copiar link</>}
                </button>
              </div>
              <div style={{ fontWeight: 600, marginBottom: 6 }}>2. Cole aqui o código que a página mostrar:</div>
              {login.code_sent ? (
                <div><Icon name="working" /> Código enviado — confirmando com o Claude Code…</div>
              ) : (
                <div style={{ display: 'flex', gap: 8 }}>
                  <input type="text" value={code} onChange={e => setCode(e.target.value)} autoComplete="off" spellCheck={false}
                    onKeyDown={e => e.key === 'Enter' && handleSubmitCode()} placeholder="Cole o código aqui…"
                    className="txt" style={{ flex: 1, fontFamily: 'monospace' }} />
                  <button onClick={handleSubmitCode} disabled={!code.trim() || busy} className="st-btn st-btn--primary">
                    <Icon name="check" /> Enviar
                  </button>
                </div>
              )}
              <div style={{ color: 'var(--muted)', fontSize: 11, marginTop: 8 }}>
                O link vale para esta autenticação e expira em {Math.round((login.timeout || 600) / 60)} min. Não compartilhe o link nem o código.
              </div>
            </>
          )}
          <div style={{ marginTop: 10 }}>
            <button onClick={handleCancel} className="st-btn" disabled={busy}>Cancelar autenticação</button>
          </div>
        </div>
      )}

      {/* ── formulário da API key ────────────────────────────────────── */}
      {isAdmin && mode === 'apikey' && !login?.active && (
        <div className="st-note st-note--warn">
          <div style={{ fontSize: 12, marginBottom: 8 }}>
            <b>Cobrança:</b> usar uma API key é cobrado por consumo no Console da Anthropic, <b>independente da assinatura Claude</b>.
            Gere a chave em{' '}
            <a href="https://console.anthropic.com/settings/keys" target="_blank" rel="noopener noreferrer"
              style={{ color: 'var(--t-blue)' }}>console.anthropic.com → API Keys</a>.
            A chave é validada na Anthropic antes de ser salva; se falhar, a anterior é mantida.
          </div>
          <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
            <input type={keyVisible ? 'text' : 'password'} value={apiKey} onChange={e => setApiKey(e.target.value)}
              placeholder="sk-ant-api03-..." autoComplete="off" spellCheck={false}
              className="txt" style={{ flex: 1, fontFamily: 'monospace' }} />
            <button onClick={() => setKeyVisible(v => !v)} className="st-btn"><Icon name={keyVisible ? 'eye-off' : 'eye'} /></button>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button onClick={handleSaveKey} disabled={busy || !apiKey.trim()} className="st-btn st-btn--primary">
              {busy ? 'Validando…' : <><Icon name="drive" /> Validar e salvar</>}
            </button>
            <button onClick={() => { setMode(null); setApiKey('') }} className="st-btn">Cancelar</button>
          </div>
        </div>
      )}

      {/* ── ações ────────────────────────────────────────────────────── */}
      <div style={{ display: 'flex', gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
        <button onClick={refresh} disabled={loading} className="st-btn st-btn--sm">
          <Icon name="refresh" /> Verificar status
        </button>
        {isAdmin && !login?.active && !pendingLogin && (
          <>
            {!authed && (
              <button onClick={() => startLogin('login')} disabled={busy} className="st-btn st-btn--primary st-btn--sm">
                <Icon name="globe" /> {data?.state === 'session_expired' || data?.state === 'disconnected' ? 'Reconectar' : 'Configurar conta Claude'}
              </button>
            )}
            {authed && effective === 'claude_ai' && (
              <button onClick={handleSwitch} disabled={busy} className="st-btn st-btn--sm">Trocar conta</button>
            )}
            {(authed || data?.state === 'inconclusive') && effective === 'claude_ai' && (
              <button onClick={() => startLogin('login')} disabled={busy} className="st-btn st-btn--sm">Reconectar</button>
            )}
            {effective === 'api_key' && (
              <button onClick={() => setMode('apikey')} className="st-btn st-btn--sm"><Icon name="key" /> Substituir chave</button>
            )}
            {effective !== 'api_key' && (
              <button onClick={handleUseKey} disabled={busy} className="st-btn st-btn--sm"><Icon name="key" /> Usar API key</button>
            )}
            {effective === 'api_key' && (
              <button onClick={handleUseSubscription} disabled={busy} className="st-btn st-btn--sm">Usar conta Claude</button>
            )}
            {data?.api_key_available && data?.api_key_source !== 'variavel-de-ambiente' && (
              <button onClick={handleRemoveKey} disabled={busy} className="st-btn st-btn--sm">Remover chave</button>
            )}
            {authed && effective === 'claude_ai' && (
              <button onClick={handleLogout} disabled={busy} className="st-btn st-btn--sm">Sair da conta</button>
            )}
            {(authed || data?.state === 'inconclusive') && (
              <button onClick={handleProbe} disabled={busy} className="st-btn st-btn--sm">Testar chamada real</button>
            )}
          </>
        )}
      </div>
    </div>
  )
}
