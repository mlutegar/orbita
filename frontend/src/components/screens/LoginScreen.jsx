import React, { useEffect, useRef, useState } from 'react'
import PairQr from '../PairQr'
import OrbitaIcon from '../OrbitaIcon'
import Icon from '../Icon'
import { Field } from '../settings/ui'
import AuthShell, { AuthHead } from '../auth/AuthShell'

const SUBTITLE = 'Controle suas sessões do Claude Code'

const fmtWait = s => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
const cap = t => (t ? t.charAt(0).toUpperCase() + t.slice(1) : t)

/** Login aceito mas cookie recusado/perdido: diz o motivo provável em vez de voltar ao login calado. */
export function sessionNotSavedMessage(loc) {
  const insecureRemote = loc.protocol === 'http:' && !/^(localhost|127\.|\[::1\])/.test(loc.hostname)
  return insecureRemote
    ? 'Sessão não pôde ser salva: o navegador recusou o cookie neste endereço. Acesse por https.'
    : 'Sessão não pôde ser salva: o navegador recusou o cookie. Ative os cookies para este site e tente de novo.'
}

/** Mensagem de erro em português; nunca diz se o e-mail existe. */
function friendlyError(status, data) {
  if (status === 401) return 'E-mail ou senha incorretos.'
  if (status === 503) return 'O servidor está sem banco de dados no momento. Tente de novo em instantes.'
  if (status === 403) return cap(data && data.error) || 'Ação não permitida.'
  return cap(data && data.error) || 'Algo deu errado. Tente novamente.'
}

/** Campo de senha: um único botão de mostrar/ocultar (o do navegador é escondido por CSS). */
function PasswordField({ label, value, onChange, autoComplete, placeholder, minLength, testId, onCaps }) {
  const [show, setShow] = useState(false)
  const caps = e => { if (onCaps && e.getModifierState) onCaps(e.getModifierState('CapsLock')) }
  return (
    <Field label={label}>
      <span className="au-pw">
        <input className="txt" type={show ? 'text' : 'password'} value={value} data-testid={testId}
          onChange={e => onChange(e.target.value)} required minLength={minLength} placeholder={placeholder}
          autoComplete={autoComplete} onKeyDown={caps} onKeyUp={caps} onBlur={() => onCaps && onCaps(false)}
          autoCapitalize="none" spellCheck={false} />
        <button type="button" className="au-eye" onClick={() => setShow(s => !s)} data-testid={testId + '-toggle'}
          aria-label={show ? 'Ocultar senha' : 'Mostrar senha'} aria-pressed={show} title={show ? 'Ocultar senha' : 'Mostrar senha'}>
          <Icon name={show ? 'eye-off' : 'eye'} size="lg" />
        </button>
      </span>
    </Field>
  )
}

/**
 * LoginScreen — entrar, primeiro acesso (criar administrador), cadastro (só se o admin liberar),
 * redefinir senha (só no próprio PC), "Esqueci minha senha" e "Entrar com QR Code" (fora do PC).
 * `reason="expired"` mostra o aviso de sessão expirada.
 */
export default function LoginScreen({ onAuth, reason }) {
  const [mode, setMode] = useState('login')   // login | register | reset | forgot | qr
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [remember, setRemember] = useState(true)
  const [caps, setCaps] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [loading, setLoading] = useState(false)
  const [lockLeft, setLockLeft] = useState(0)       // segundos de bloqueio por muitas tentativas
  const [setup, setSetup] = useState(null)          // /api/setup/status
  const [showQr, setShowQr] = useState(() => typeof location !== 'undefined' && location.hash === '#pair')
  const lockUntil = useRef(0)

  useEffect(() => {
    fetch('/api/setup/status')
      .then(r => (r.ok ? r.json() : null))
      .then(d => {
        if (!d) return
        setSetup(d)
        if (d.needs_admin && d.can_create) setMode('register')
      })
      .catch(() => {})
  }, [])

  const needsAdmin = !!(setup && setup.needs_admin)
  const canCreate = !!(setup && setup.can_create)
  const isLocal = !!(setup && setup.local)
  const canSignup = !!(setup && setup.allow_signup)

  // Contagem regressiva do bloqueio (rate-limit do servidor).
  useEffect(() => {
    if (lockLeft <= 0) return undefined
    const id = setInterval(() => {
      const left = Math.max(0, Math.ceil((lockUntil.current - Date.now()) / 1000))
      setLockLeft(left)
      if (left === 0) setError('')
    }, 1000)
    return () => clearInterval(id)
  }, [lockLeft > 0])   // eslint-disable-line react-hooks/exhaustive-deps

  // No PC, sem administrador: percebe quando o admin foi criado pelo celular e segue.
  useEffect(() => {
    if (!(needsAdmin && isLocal && showQr)) return undefined
    const id = setInterval(() => {
      fetch('/api/setup/status').then(r => (r.ok ? r.json() : null)).then(d => {
        if (d && !d.needs_admin) { clearInterval(id); location.reload() }
      }).catch(() => {})
    }, 3000)
    return () => clearInterval(id)
  }, [needsAdmin, isLocal, showQr])

  function go(m) { setMode(m); setError(''); setSuccess('') }

  async function submit(e) {
    e.preventDefault()
    if (loading || lockLeft > 0) return
    setError(''); setSuccess(''); setLoading(true)
    try {
      if (mode === 'reset') {
        const res = await fetch('/api/auth/reset-password', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, new_password: newPassword }),
        })
        const data = await res.json().catch(() => ({}))
        if (!res.ok) { setError(res.status === 404 ? 'Não foi possível redefinir a senha para este e-mail.' : friendlyError(res.status, data)); return }
        setSuccess('Senha redefinida! Você já pode entrar.')
        setMode('login'); setPassword(''); setNewPassword('')
        return
      }
      const endpoint = mode === 'login' ? '/api/auth/login' : (needsAdmin ? '/api/setup/admin' : '/api/auth/register')
      const body = mode === 'login' ? { email, password, remember } : { email, name, password }
      const res = await fetch(endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
        body: JSON.stringify(body),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        if (res.status === 429) {
          const secs = Math.max(1, Number(data.retry_after) || Number(res.headers.get('Retry-After')) || 60)
          lockUntil.current = Date.now() + secs * 1000
          setLockLeft(secs)
          setError('Muitas tentativas.')
        } else {
          setError(friendlyError(res.status, data))
        }
        return
      }
      if (mode === 'login') {
        // P54: o servidor aceitou, mas o navegador precisa ter GUARDADO o cookie. Confere antes de entrar.
        const me = await fetch('/api/auth/me', { credentials: 'same-origin' }).catch(() => null)
        if (me && me.status === 401) {
          setError(sessionNotSavedMessage(location))
          return
        }
      }
      onAuth(data.user)
    } catch {
      setError('Sem conexão com o servidor. Verifique a rede e tente de novo.')
    } finally {
      setLoading(false)
    }
  }

  // ── Painéis informativos ────────────────────────────────────────────────
  if (mode === 'forgot') {
    return (
      <AuthShell info={setup} testId="auth-forgot">
        <AuthHead icon={<Icon name="key" size={40} />} title="Esqueci minha senha" />
        <p className="au-note" data-testid="forgot-text">
          Abra o Órbita no computador onde ele está instalado e use <b>Configurações &gt; Conta</b>, ou peça a um administrador.
        </p>
        <button type="button" className="au-btn au-btn--ghost" onClick={() => go('login')} data-testid="auth-back">
          <Icon name="arrow-left" /> Voltar para entrar
        </button>
      </AuthShell>
    )
  }
  if (mode === 'qr') {
    return (
      <AuthShell info={setup} testId="auth-qr">
        <AuthHead icon={<Icon name="phone" size={40} />} title="Entrar com QR Code" />
        <ol className="au-steps" data-testid="qr-steps">
          <li>No computador onde o Órbita está instalado, abra o menu e escolha <b>Abrir no celular</b>.</li>
          <li>Aponte a câmera deste celular para o QR Code que aparece na tela do PC.</li>
          <li>Toque no link: o celular entra sem pedir senha e fica conectado por 30 dias.</li>
        </ol>
        <button type="button" className="au-btn au-btn--ghost" onClick={() => go('login')} data-testid="auth-back">
          <Icon name="arrow-left" /> Voltar para entrar
        </button>
      </AuthShell>
    )
  }

  // ── Formulário ──────────────────────────────────────────────────────────
  const subtitle = needsAdmin ? 'Crie o administrador deste Órbita'
    : mode === 'register' ? 'Crie sua conta'
    : mode === 'reset' ? 'Redefina sua senha' : SUBTITLE
  const blocked = lockLeft > 0
  const submitLabel = loading ? 'Entrando…' : mode === 'login' ? 'Entrar' : mode === 'register' ? 'Criar conta' : 'Redefinir senha'

  return (
    <AuthShell info={setup}>
      <AuthHead icon={<OrbitaIcon size={56} title="Órbita" />} subtitle={subtitle} />

      {reason === 'expired' && mode === 'login' && !success && (
        <div className="au-alert au-alert--warn" role="status" data-testid="auth-expired">
          <Icon name="clock" /> <span>Sua sessão expirou. Entre de novo para continuar.</span>
        </div>
      )}

      {needsAdmin && !canCreate && (
        <div className="au-alert au-alert--warn" data-testid="setup-remote-notice">
          <Icon name="info" />
          <span>O Órbita ainda não tem administrador. Por segurança, ele só pode ser criado abrindo o Órbita{' '}
            <b>no próprio computador onde está instalado</b> ou escaneando o <b>QR Code</b> mostrado nele
            (Órbita &gt; Parear celular).</span>
        </div>
      )}

      {!(needsAdmin && !canCreate) && (
        <form onSubmit={submit} className="au-form" noValidate={false}>
          {mode === 'register' && (
            <Field label="Nome">
              <input className="txt" type="text" value={name} onChange={e => setName(e.target.value)}
                placeholder="Seu nome" autoComplete="name" data-testid="auth-name" />
            </Field>
          )}
          <Field label="E-mail">
            <input className="txt" type="email" value={email} onChange={e => setEmail(e.target.value)}
              placeholder="voce@exemplo.com" required autoComplete="username" autoCapitalize="none"
              spellCheck={false} data-testid="auth-email" />
          </Field>

          {mode !== 'reset' ? (
            <PasswordField label="Senha" value={password} onChange={setPassword} testId="auth-password"
              placeholder={mode === 'register' ? 'Mínimo 8 caracteres' : 'Sua senha'}
              minLength={mode === 'register' ? 8 : undefined} onCaps={setCaps}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
          ) : (
            <PasswordField label="Nova senha" value={newPassword} onChange={setNewPassword} testId="auth-new-password"
              placeholder="Mínimo 8 caracteres" minLength={8} onCaps={setCaps} autoComplete="new-password" />
          )}

          {caps && (
            <div className="au-caps" role="status" data-testid="auth-caps">
              <Icon name="warn" /> Caps Lock está ligado
            </div>
          )}

          {mode === 'login' && (
            <label className="au-check">
              <input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)} data-testid="auth-remember" />
              <span>Manter conectado neste aparelho</span>
            </label>
          )}

          {success && <div className="au-alert au-alert--ok" role="status" data-testid="auth-success"><Icon name="done" /> <span>{success}</span></div>}
          {(error || blocked) && (
            <div className="au-alert au-alert--err" role="alert" data-testid="auth-error">
              <Icon name="error" />
              <span>
                {error}
                {blocked && <> Tente novamente em <b data-testid="auth-countdown">{fmtWait(lockLeft)}</b>.</>}
              </span>
            </div>
          )}

          <button type="submit" className="au-btn" disabled={loading || blocked} data-testid="auth-submit" aria-busy={loading}>
            {loading && <Icon name="working" />}{submitLabel}
          </button>
        </form>
      )}

      {needsAdmin && isLocal && (
        <div className="au-extra">
          {!showQr
            ? <button type="button" className="au-btn au-btn--ghost" onClick={() => setShowQr(true)}><Icon name="phone" /> Criar pelo celular (QR Code)</button>
            : <PairQr qrSize={200} />}
        </div>
      )}

      {mode === 'login' && !needsAdmin && (
        <div className="au-links">
          <button type="button" className="au-link" onClick={() => (isLocal ? go('reset') : go('forgot'))} data-testid="auth-forgot-link">
            Esqueci minha senha
          </button>
          {!isLocal && (
            <button type="button" className="au-link" onClick={() => go('qr')} data-testid="auth-qr-link">
              <Icon name="phone" /> Entrar com QR Code
            </button>
          )}
        </div>
      )}

      {!needsAdmin && (
        <div className="au-switch">
          {mode === 'login' && canSignup && (
            <>Não tem conta? <button type="button" className="au-link" onClick={() => go('register')} data-testid="auth-signup-link">Criar conta</button></>
          )}
          {mode === 'register' && (
            <>Já tem conta? <button type="button" className="au-link" onClick={() => go('login')}>Entrar</button></>
          )}
          {mode === 'reset' && (
            <>Lembrou a senha? <button type="button" className="au-link" onClick={() => go('login')}>Entrar</button></>
          )}
        </div>
      )}
    </AuthShell>
  )
}
