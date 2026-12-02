import React, { useEffect, useState } from 'react'
import PairQr from '../PairQr'
import OrbitaIcon from '../OrbitaIcon'
import Icon from '../Icon'

const labelStyle = {
  display: 'block',
  fontSize: '12px',
  fontWeight: 600,
  color: 'var(--muted, #888)',
  marginBottom: '6px',
  textTransform: 'uppercase',
  letterSpacing: '0.05em',
}

const inputStyle = {
  width: '100%',
  padding: '10px 12px',
  borderRadius: '8px',
  border: '1px solid var(--border, var(--z700))',
  background: 'var(--input-bg, var(--z900))',
  color: 'var(--text, #e8e8e8)',
  fontSize: '14px',
  outline: 'none',
  boxSizing: 'border-box',
}

const linkBtnStyle = {
  background: 'none',
  border: 'none',
  color: '#3b82f6',
  cursor: 'pointer',
  fontSize: '13px',
  padding: 0,
  textDecoration: 'underline',
}

/**
 * LoginScreen — tela de login/registro do Claude Web.
 *
 * Aparece quando o banco de dados está ativo e o usuário não está autenticado.
 * O primeiro acesso mostra o formulário de REGISTRO (cria o admin).
 * Acessos subsequentes mostram o formulário de LOGIN.
 */
export default function LoginScreen({ onAuth }) {
  const [mode, setMode] = useState('login')   // 'login' | 'register' | 'reset'
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [loading, setLoading] = useState(false)
  // Primeiro acesso (nenhum usuario): so o proprio PC pode criar o administrador.
  const [setup, setSetup] = useState(null)   // { needs_admin, local } | null

  useEffect(() => {
    fetch('/api/setup/status')
      .then(r => (r.ok ? r.json() : null))
      .then(d => {
        if (d && d.needs_admin) {
          setSetup(d)
          if (d.can_create) setMode('register')
        }
      })
      .catch(() => {})
  }, [])

  const needsAdmin = !!(setup && setup.needs_admin)
  const canCreate = !!(setup && setup.can_create)
  // No PC, sem administrador: o QR deixa criar a conta pelo celular (abre sozinho com #pair).
  const [showQr, setShowQr] = useState(() => typeof location !== 'undefined' && location.hash === '#pair')

  // Enquanto o QR está na tela, percebe quando o admin foi criado (no celular) e segue.
  useEffect(() => {
    if (!(needsAdmin && setup.local && showQr)) return undefined
    const id = setInterval(() => {
      fetch('/api/setup/status').then(r => (r.ok ? r.json() : null)).then(d => {
        if (d && !d.needs_admin) { clearInterval(id); location.reload() }
      }).catch(() => {})
    }, 3000)
    return () => clearInterval(id)
  }, [needsAdmin, setup, showQr])

  async function submit(e) {
    e.preventDefault()
    setError('')
    setSuccess('')
    setLoading(true)
    try {
      // Reset de senha
      if (mode === 'reset') {
        const res = await fetch('/api/auth/reset-password', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, new_password: newPassword }),
        })
        const data = await res.json()
        if (!res.ok) {
          setError(data.error || 'Erro ao redefinir senha')
          return
        }
        setSuccess('Senha redefinida! Você pode fazer login agora.')
        setMode('login')
        setPassword('')
        setNewPassword('')
        return
      }

      // Login ou Registro
      const endpoint = mode === 'login'
        ? '/api/auth/login'
        : (needsAdmin ? '/api/setup/admin' : '/api/auth/register')
      const body = mode === 'login'
        ? { email, password }
        : { email, name, password }

      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const data = await res.json()
      if (!res.ok) {
        // Se email duplicado, mostrar mensagem amigável
        if (res.status === 409) {
          setError(data.error || 'E-mail já cadastrado')
        } else {
          setError(data.error || 'Erro desconhecido')
        }
        return
      }
      onAuth(data.user)
    } catch (err) {
      setError('Erro de conexão com o servidor')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: '100dvh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      background: 'var(--bg, var(--z900))',
      padding: '24px',
    }}>
      <div style={{
        width: '100%',
        maxWidth: '400px',
        background: 'var(--surface, var(--z900))',
        border: '1px solid var(--border, var(--z700))',
        borderRadius: '16px',
        padding: '32px',
        boxShadow: '0 8px 32px rgba(0,0,0,0.4)',
      }}>
        {/* Logo / título */}
        <div style={{ textAlign: 'center', marginBottom: '28px' }}>
          <div style={{ marginBottom: '8px', display: 'flex', justifyContent: 'center', color: 'var(--purple, #7c3aed)' }}><OrbitaIcon size={48} title="Órbita" /></div>
          <h1 style={{
            margin: 0,
            fontSize: '22px',
            fontWeight: 700,
            color: 'var(--text, #e8e8e8)',
          }}>Órbita</h1>
          <p style={{
            margin: '4px 0 0',
            fontSize: '13px',
            color: 'var(--muted, #888)',
          }}>
            {needsAdmin ? 'Criar administrador'
              : mode === 'login' ? 'Entre na sua conta'
              : mode === 'register' ? 'Crie sua conta' : 'Redefinir sua senha'}
          </p>
        </div>

        {/* Aviso reset (apenas localhost) */}
        {mode === 'reset' && (
          <div style={{
            background: 'var(--blue-dim)',
            border: '1px solid #3b82f6',
            borderRadius: '8px',
            padding: '12px 14px',
            marginBottom: '20px',
            fontSize: '12px',
            color: 'var(--t-blue2)',
            lineHeight: '1.5',
          }}>
            <strong><Icon name="info" /> Importante:</strong> A redefinição de senha só funciona acessando de{' '}
            <code style={{ background: 'var(--card2)', padding: '2px 6px', borderRadius: '4px' }}>
              localhost
            </code>. Se estiver acessando remotamente (Tailscale/IP externo), use o comando CLI no computador:{' '}
            <code style={{ background: 'var(--card2)', padding: '2px 6px', borderRadius: '4px' }}>
              python reset_password.py
            </code>
          </div>
        )}

        {needsAdmin && !canCreate && (
          <div data-testid="setup-remote-notice" style={{
            background: 'var(--amber-dim)',
            border: '1px solid #f59e0b',
            borderRadius: '8px',
            padding: '12px 14px',
            fontSize: '13px',
            color: 'var(--t-amber)',
            lineHeight: '1.5',
          }}>
            O Órbita ainda não tem administrador. Por segurança, ele só pode ser criado
            abrindo o Órbita <strong>no próprio computador onde está instalado</strong> ou
            escaneando o <strong>QR Code</strong> mostrado nele (Órbita &gt; Parear celular).
          </div>
        )}

        {!(needsAdmin && !canCreate) && (
        <form onSubmit={submit}>
          {/* Nome (apenas no registro) */}
          {mode === 'register' && (
            <div style={{ marginBottom: '14px' }}>
              <label style={labelStyle}>Nome</label>
              <input
                type="text"
                value={name}
                onChange={e => setName(e.target.value)}
                placeholder="Seu nome"
                style={inputStyle}
                autoComplete="name"
              />
            </div>
          )}

          {/* E-mail */}
          <div style={{ marginBottom: '14px' }}>
            <label style={labelStyle}>E-mail</label>
            <input
              type="email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              placeholder="voce@exemplo.com"
              required
              style={inputStyle}
              autoComplete="email"
            />
          </div>

          {/* Senha (login e registro) */}
          {mode !== 'reset' && (
            <div style={{ marginBottom: '20px', position: 'relative' }}>
              <label style={labelStyle}>Senha</label>
              <input
                type={showPassword ? 'text' : 'password'}
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder={mode === 'register' ? 'Mínimo 8 caracteres' : '••••••••'}
                required
                minLength={mode === 'register' ? 8 : undefined}
                style={{ ...inputStyle, paddingRight: '40px' }}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                style={{
                  position: 'absolute',
                  right: '8px',
                  top: '32px',
                  background: 'none',
                  border: 'none',
                  cursor: 'pointer',
                  fontSize: '18px',
                  padding: '4px 8px',
                }}
                title={showPassword ? 'Ocultar senha' : 'Mostrar senha'}
              >
                {showPassword ? <Icon name="eye" /> : <><Icon name="eye" />{"‍"}<Icon name="chat" /></>}
              </button>
            </div>
          )}

          {/* Nova Senha (reset) */}
          {mode === 'reset' && (
            <div style={{ marginBottom: '20px', position: 'relative' }}>
              <label style={labelStyle}>Nova Senha</label>
              <input
                type={showPassword ? 'text' : 'password'}
                value={newPassword}
                onChange={e => setNewPassword(e.target.value)}
                placeholder="Mínimo 8 caracteres"
                required
                minLength={8}
                style={{ ...inputStyle, paddingRight: '40px' }}
                autoComplete="new-password"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                style={{
                  position: 'absolute',
                  right: '8px',
                  top: '32px',
                  background: 'none',
                  border: 'none',
                  cursor: 'pointer',
                  fontSize: '18px',
                  padding: '4px 8px',
                }}
                title={showPassword ? 'Ocultar senha' : 'Mostrar senha'}
              >
                {showPassword ? <Icon name="eye" /> : <><Icon name="eye" />{"‍"}<Icon name="chat" /></>}
              </button>
            </div>
          )}

          {/* Sucesso */}
          {success && (
            <div style={{
              background: 'var(--green-dim)',
              border: '1px solid #1d7f1d',
              borderRadius: '8px',
              padding: '10px 14px',
              marginBottom: '16px',
              fontSize: '13px',
              color: 'var(--t-green2)',
            }}>
              {success}
            </div>
          )}

          {/* Erro */}
          {error && (
            <div style={{
              background: 'var(--red-dim)',
              border: '1px solid var(--red-dim)',
              borderRadius: '8px',
              padding: '10px 14px',
              marginBottom: '16px',
              fontSize: '13px',
              color: 'var(--t-red2)',
            }}>
              {error}
            </div>
          )}

          {/* Botão submit */}
          <button
            type="submit"
            disabled={loading}
            style={{
              width: '100%',
              padding: '12px',
              borderRadius: '10px',
              border: 'none',
              background: loading ? '#374151' : '#2563eb',
              color: '#fff',
              fontSize: '15px',
              fontWeight: 600,
              cursor: loading ? 'not-allowed' : 'pointer',
              transition: 'background 0.15s',
            }}
          >
            {loading
              ? 'Aguarde…'
              : mode === 'login' ? 'Entrar' : mode === 'register' ? 'Criar conta' : 'Redefinir Senha'}
          </button>
        </form>
        )}

        {/* Sem administrador, no próprio PC: criar a conta pelo celular (QR Code) */}
        {needsAdmin && setup.local && (
          <div style={{ marginTop: '16px', textAlign: 'center' }}>
            {!showQr ? (
              <button type="button" className="confirm-btn" onClick={() => setShowQr(true)}>
                <Icon name="phone" /> Criar pelo celular (QR Code)
              </button>
            ) : (
              <PairQr qrSize={200} />
            )}
          </div>
        )}

        {/* Link "Esqueci minha senha" (apenas no modo login) */}
        {mode === 'login' && !needsAdmin && (
          <div style={{
            marginTop: '12px',
            textAlign: 'center',
            fontSize: '13px',
          }}>
            <button
              onClick={() => { setMode('reset'); setError(''); setSuccess('') }}
              style={linkBtnStyle}
            >
              Esqueci minha senha
            </button>
          </div>
        )}

        {/* Alternar modo */}
        <div style={{
          display: needsAdmin ? 'none' : undefined,
          marginTop: '20px',
          textAlign: 'center',
          fontSize: '13px',
          color: 'var(--muted, #888)',
        }}>
          {mode === 'login' ? (
            <>
              Primeira vez?{' '}
              <button
                onClick={() => { setMode('register'); setError(''); setSuccess('') }}
                style={linkBtnStyle}
              >
                Criar conta
              </button>
            </>
          ) : mode === 'register' ? (
            <>
              Já tem conta?{' '}
              <button
                onClick={() => { setMode('login'); setError(''); setSuccess('') }}
                style={linkBtnStyle}
              >
                Entrar
              </button>
            </>
          ) : (
            <>
              Lembrou a senha?{' '}
              <button
                onClick={() => { setMode('login'); setError('') }}
                style={linkBtnStyle}
              >
                Entrar
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
