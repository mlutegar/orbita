import React, { useState } from 'react'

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
  border: '1px solid var(--border, #2a2a2a)',
  background: 'var(--input-bg, #111)',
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
  const [mode, setMode] = useState('login')   // 'login' | 'register'
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const endpoint = mode === 'login' ? '/api/auth/login' : '/api/auth/register'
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
        setError(data.error || 'Erro desconhecido')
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
      background: 'var(--bg, #0f0f0f)',
      padding: '24px',
    }}>
      <div style={{
        width: '100%',
        maxWidth: '400px',
        background: 'var(--surface, #1a1a1a)',
        border: '1px solid var(--border, #2a2a2a)',
        borderRadius: '16px',
        padding: '32px',
        boxShadow: '0 8px 32px rgba(0,0,0,0.4)',
      }}>
        {/* Logo / título */}
        <div style={{ textAlign: 'center', marginBottom: '28px' }}>
          <div style={{ fontSize: '36px', marginBottom: '8px' }}>🪐</div>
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
            {mode === 'login' ? 'Entre na sua conta' : 'Crie sua conta de administrador'}
          </p>
        </div>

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

          {/* Senha */}
          <div style={{ marginBottom: '20px' }}>
            <label style={labelStyle}>Senha</label>
            <input
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              placeholder={mode === 'register' ? 'Mínimo 8 caracteres' : '••••••••'}
              required
              minLength={mode === 'register' ? 8 : undefined}
              style={inputStyle}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            />
          </div>

          {/* Erro */}
          {error && (
            <div style={{
              background: '#3b0000',
              border: '1px solid #7f1d1d',
              borderRadius: '8px',
              padding: '10px 14px',
              marginBottom: '16px',
              fontSize: '13px',
              color: '#fca5a5',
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
              : mode === 'login' ? 'Entrar' : 'Criar conta'}
          </button>
        </form>

        {/* Alternar modo */}
        <div style={{
          marginTop: '20px',
          textAlign: 'center',
          fontSize: '13px',
          color: 'var(--muted, #888)',
        }}>
          {mode === 'login' ? (
            <>
              Primeira vez?{' '}
              <button
                onClick={() => { setMode('register'); setError('') }}
                style={linkBtnStyle}
              >
                Criar conta
              </button>
            </>
          ) : (
            <>
              Já tem conta?{' '}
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
