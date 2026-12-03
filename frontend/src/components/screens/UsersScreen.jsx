import React, { useCallback, useEffect, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { useAuthContext } from '../../context/AuthContext'
import { useUiActions } from '../../context/UiActionsContext'
import { Card, Toggle, Field, Message } from '../settings/ui'
import Icon from '../Icon'

const fmtDate = s => {
  if (!s) return '—'
  try { return new Date(s).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return s }
}

/** Administração > Usuários — só para admin: listar, criar, remover e tornar admin. */
export default function UsersScreen({ active }) {
  const { dispatch } = useApp()
  const { user, dbEnabled } = useAuthContext()
  const { invoke } = useUiActions()
  const isAdmin = !!(dbEnabled && user?.is_admin)

  const [users, setUsers] = useState(null)
  const [msg, setMsg] = useState(null)
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [pass, setPass] = useState('')
  const [admin, setAdmin] = useState(false)
  const [busy, setBusy] = useState(false)
  const [allowSignup, setAllowSignup] = useState(false)
  const [envLocked, setEnvLocked] = useState(false)

  const load = useCallback(() => {
    apiFetch('/api/users').then(r => r.json()).then(d => { if (d.users) setUsers(d.users); setAllowSignup(!!d.allow_signup); setEnvLocked(!!d.signup_env_locked) }).catch(() => {})
  }, [])
  useEffect(() => { if (active && isAdmin) load() }, [active, isAdmin, load])

  // Quem não é admin não vê esta tela: se chegar aqui, volta.
  useEffect(() => {
    if (active && !isAdmin) dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }, [active, isAdmin, dispatch])
  if (!isAdmin) return null

  async function create(e) {
    e.preventDefault()
    setMsg(null); setBusy(true)
    try {
      const res = await api('/api/users', { email, name, password: pass, is_admin: admin }, { noRetry: true })
      const data = await res.json()
      if (!res.ok) { setMsg({ ok: false, text: data.error || 'Erro ao criar usuário.' }); return }
      setMsg({ ok: true, text: `Usuário ${data.user.email} criado.` })
      setEmail(''); setName(''); setPass(''); setAdmin(false)
      load()
    } catch { setMsg({ ok: false, text: 'Erro de conexão.' }) } finally { setBusy(false) }
  }

  async function toggleSignup(on) {
    setMsg(null); setAllowSignup(on)
    try {
      const res = await api('/api/users/allow-signup', { enabled: on }, { noRetry: true })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) { setAllowSignup(!on); setMsg({ ok: false, text: data.error || 'Erro ao salvar.' }); return }
      setAllowSignup(!!data.allow_signup)
    } catch { setAllowSignup(!on); setMsg({ ok: false, text: 'Erro de conexão.' }) }
  }

  async function remove(u) {
    const ok = await invoke('confirm', {
      title: 'Remover usuário', danger: true, confirmLabel: 'Remover',
      message: `Remover ${u.email}? Esta ação é irreversível.`,
    })
    if (!ok) return
    setMsg(null)
    try {
      const res = await api('/api/users/delete', { id: u.id }, { noRetry: true })
      const data = await res.json()
      if (!res.ok) { setMsg({ ok: false, text: data.error || 'Erro ao remover.' }); return }
      load()
    } catch { setMsg({ ok: false, text: 'Erro de conexão.' }) }
  }

  async function setAdminRole(u, make) {
    setMsg(null)
    try {
      const res = await api('/api/users/set-admin', { id: u.id, is_admin: make }, { noRetry: true })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) { setMsg({ ok: false, text: data.error || 'Erro ao alterar o papel.' }); return }
      load()
    } catch { setMsg({ ok: false, text: 'Erro de conexão.' }) }
  }

  return (
    <div className={'scr' + (active ? ' on' : '')} id="users-scr">
      <div className="top">
        <button data-testid="users-back" onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'chat' })}>‹ Voltar</button>
        <div className="title">Administração · Usuários</div>
      </div>
      <div className="st-content" data-testid="users-content">
        <Card title="Usuários" desc="Quem pode entrar neste Órbita. Só administradores veem esta tela.">
          {users === null && <div className="st-row-desc">Carregando…</div>}
          {(users || []).map(u => (
            <div key={u.id} className="st-list-item" data-testid="user-row">
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 14, display: 'flex', alignItems: 'center', gap: 6, minWidth: 0 }}>
                  <b className="st-ellipsis">{u.email}</b>
                  {u.is_admin && <span className="st-badge">admin</span>}
                  {u.id === user.id && <span className="st-badge st-badge--ok">você</span>}
                </div>
                <div className="st-row-desc">{u.name || '—'} · último login {fmtDate(u.last_login_at)} · sessões {u.active_sessions ?? 0}</div>
              </div>
              {u.id !== user.id && (
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                  <button className="st-btn st-btn--sm" data-testid="user-toggle-admin" onClick={() => setAdminRole(u, !u.is_admin)}>
                    {u.is_admin ? 'Remover admin' : 'Tornar admin'}
                  </button>
                  <button className="st-btn st-btn--sm st-btn--danger" data-testid="user-remove" onClick={() => remove(u)}>Remover</button>
                </div>
              )}
            </div>
          ))}
        </Card>

        <Card title="Cadastro" desc="Mostra “Criar conta” na tela de entrada para qualquer pessoa que alcançar este Órbita.">
          <Toggle testId="allow-signup" checked={allowSignup && !envLocked} onChange={toggleSignup}
            label="Permitir cadastro" desc={envLocked ? 'Bloqueado neste servidor (ALLOW_REGISTER=false).' : 'Desligado por padrão. Quem se cadastra vira usuário comum, não administrador.'} />
        </Card>

        <Card title="Criar usuário" desc="A pessoa entra com este e-mail e senha (mínimo 8 caracteres).">
          <form onSubmit={create} style={{ display: 'flex', flexDirection: 'column' }}>
            <Field label="E-mail"><input className="txt" type="email" value={email} onChange={e => setEmail(e.target.value)} /></Field>
            <Field label="Nome (opcional)"><input className="txt" type="text" value={name} onChange={e => setName(e.target.value)} /></Field>
            <Field label="Senha"><input className="txt" type="password" value={pass} onChange={e => setPass(e.target.value)} autoComplete="new-password" /></Field>
            <div style={{ height: 6 }} />
            <Toggle checked={admin} onChange={setAdmin} label="Administrador" desc="Pode criar e remover usuários." />
            <div className="st-actions">
              <button className="st-btn st-btn--primary" type="submit" disabled={busy || !email || !pass}>
                {busy ? 'Criando…' : <><Icon name="plus" />{" Criar usuário"}</>}
              </button>
            </div>
            <Message msg={msg} />
          </form>
        </Card>
      </div>
    </div>
  )
}
