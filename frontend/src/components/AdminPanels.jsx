import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../api'
import { useAuthContext } from '../context/AuthContext'
import { useUiActions } from '../context/UiActionsContext'
import { Card, Toggle, Field, Message } from './settings/ui'
import Icon from './Icon'

const MIN_PASS = 8

const fmtDate = s => {
  if (!s) return '—'
  try { return new Date(s).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return s }
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true } catch { /* http sem clipboard: cai no fallback */ }
  try {
    const ta = document.createElement('textarea')
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0'
    document.body.appendChild(ta); ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch { return false }
}

/** Carrega /api/users (lista + estado do cadastro). Só admin. */
function useUsers(enabled) {
  const [data, setData] = useState(null)
  const load = useCallback(() => {
    apiFetch('/api/users').then(r => r.json()).then(d => { if (d.users) setData(d) }).catch(() => {})
  }, [])
  useEffect(() => { if (enabled) load() }, [enabled, load])
  return [data, load]
}

/** Configurações > Administração > Usuários. */
export function AdminUsersPanel() {
  const { user } = useAuthContext()
  const { invoke } = useUiActions()
  const [data, load] = useUsers(true)
  const users = data?.users || null

  const [msg, setMsg] = useState(null)
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [pass, setPass] = useState('')
  const [admin, setAdmin] = useState(false)
  const [busy, setBusy] = useState(false)
  const [created, setCreated] = useState(null)      // resumo do último criado (sem senha)
  const [copied, setCopied] = useState(false)
  const [resetId, setResetId] = useState(null)
  const [resetPass, setResetPass] = useState('')

  async function post(url, body, okText) {
    setMsg(null)
    try {
      const res = await api(url, body, { noRetry: true })
      const d = await res.json().catch(() => ({}))
      if (!res.ok) { setMsg({ ok: false, text: d.error || 'Não foi possível concluir.' }); return null }
      if (okText) setMsg({ ok: true, text: okText })
      load()
      return d
    } catch { setMsg({ ok: false, text: 'Erro de conexão.' }); return null }
  }

  async function create(e) {
    e.preventDefault()
    setMsg(null); setCreated(null)
    if (pass.length < MIN_PASS) { setMsg({ ok: false, text: `A senha deve ter ao menos ${MIN_PASS} caracteres.` }); return }
    setBusy(true)
    try {
      const res = await api('/api/users', { email, name, password: pass, is_admin: admin }, { noRetry: true })
      const d = await res.json().catch(() => ({}))
      if (!res.ok) { setMsg({ ok: false, text: d.error || 'Erro ao criar usuário.' }); return }
      setCreated({ email: d.user.email, is_admin: !!d.user.is_admin })
      setCopied(false)
      setEmail(''); setName(''); setPass(''); setAdmin(false)
      load()
    } catch { setMsg({ ok: false, text: 'Erro de conexão.' }) } finally { setBusy(false) }
  }

  async function copyInstructions() {
    const text = `Acesso ao Órbita\nEndereço: ${location.origin}\nE-mail: ${created.email}\n(A senha foi combinada à parte.)`
    setCopied(await copyText(text))
  }

  async function remove(u) {
    const ok = await invoke('confirm', {
      title: 'Remover usuário', danger: true, confirmLabel: 'Remover',
      message: `Remover ${u.email}? Esta ação é irreversível.`,
    })
    if (ok) await post('/api/users/delete', { id: u.id }, `${u.email} removido.`)
  }

  async function endSessions(u) {
    const ok = await invoke('confirm', {
      title: 'Encerrar sessões', danger: true, confirmLabel: 'Encerrar',
      message: `Desconectar ${u.email} de todos os aparelhos?`,
    })
    if (ok) await post('/api/users/end-sessions', { id: u.id }, `Sessões de ${u.email} encerradas.`)
  }

  async function resetPassword(u) {
    if (resetPass.length < MIN_PASS) { setMsg({ ok: false, text: `A senha deve ter ao menos ${MIN_PASS} caracteres.` }); return }
    const d = await post('/api/users/reset-password', { id: u.id, password: resetPass },
      `Senha de ${u.email} redefinida; as sessões dele foram encerradas.`)
    if (d) { setResetId(null); setResetPass('') }
  }

  return (
    <>
      <Card icon="users" title="Usuários" desc="Quem pode entrar neste Órbita. Só administradores veem esta seção.">
        {users === null && <div className="st-row-desc">Carregando…</div>}
        {(users || []).map(u => {
          const me = u.id === user?.id
          return (
            <div key={u.id} className="st-list-item st-user" data-testid="user-row" style={{ flexWrap: 'wrap' }}>
              <div style={{ flex: '1 1 220px', minWidth: 0 }}>
                <div style={{ fontSize: 14, display: 'flex', alignItems: 'center', gap: 6, minWidth: 0 }}>
                  <b className="st-ellipsis">{u.email}</b>
                  {u.is_admin && <span className="st-badge">admin</span>}
                  {me && <span className="st-badge st-badge--ok">você</span>}
                </div>
                <div className="st-row-desc">{u.name || '—'} · último login {fmtDate(u.last_login_at)} · sessões {u.active_sessions ?? 0}</div>
              </div>
              {!me && (
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                  <button className="st-btn st-btn--sm" data-testid="user-toggle-admin"
                    onClick={() => post('/api/users/set-admin', { id: u.id, is_admin: !u.is_admin })}>
                    {u.is_admin ? 'Remover admin' : 'Tornar admin'}
                  </button>
                  <button className="st-btn st-btn--sm" data-testid="user-reset"
                    onClick={() => { setResetId(resetId === u.id ? null : u.id); setResetPass(''); setMsg(null) }}>Redefinir senha</button>
                  <button className="st-btn st-btn--sm" data-testid="user-end-sessions" disabled={!u.active_sessions}
                    onClick={() => endSessions(u)}>Encerrar sessões</button>
                  <button className="st-btn st-btn--sm st-btn--danger" data-testid="user-remove" onClick={() => remove(u)}>Remover</button>
                </div>
              )}
              {!me && resetId === u.id && (
                <div style={{ flexBasis: '100%', display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }} data-testid="reset-form">
                  <input className="txt" style={{ flex: '1 1 200px' }} type="password" autoComplete="new-password"
                    data-testid="reset-pass" placeholder={`Nova senha (mín. ${MIN_PASS})`}
                    value={resetPass} onChange={e => setResetPass(e.target.value)} />
                  <button className="st-btn st-btn--primary st-btn--sm" data-testid="reset-submit" onClick={() => resetPassword(u)}>Salvar senha</button>
                </div>
              )}
            </div>
          )
        })}
        <Message msg={msg} />
      </Card>

      <Card icon="plus" title="Criar usuário" desc={`A pessoa entra com este e-mail e senha (mínimo ${MIN_PASS} caracteres).`}>
        <form onSubmit={create} style={{ display: 'flex', flexDirection: 'column' }}>
          <Field label="E-mail"><input className="txt" data-testid="new-email" type="email" value={email} onChange={e => setEmail(e.target.value)} /></Field>
          <Field label="Nome (opcional)"><input className="txt" data-testid="new-name" type="text" value={name} onChange={e => setName(e.target.value)} /></Field>
          <Field label="Senha"><input className="txt" data-testid="new-pass" type="password" value={pass} onChange={e => setPass(e.target.value)} autoComplete="new-password" /></Field>
          <div style={{ height: 6 }} />
          <Toggle testId="new-admin" checked={admin} onChange={setAdmin} label="Administrador" desc="Pode criar e remover usuários." />
          <div className="st-actions">
            <button className="st-btn st-btn--primary" data-testid="new-submit" type="submit" disabled={busy || !email || !pass}>
              {busy ? 'Criando…' : <><Icon name="plus" />{' Criar usuário'}</>}
            </button>
          </div>
        </form>
        {created && (
          <div className="st-summary" role="status" data-testid="created-summary">
            <div><b>Usuário criado</b></div>
            <div>E-mail: <b>{created.email}</b>{created.is_admin ? ' (administrador)' : ''}</div>
            <div>Senha: definida</div>
            <div className="st-actions" style={{ marginTop: 8 }}>
              <button className="st-btn st-btn--sm" data-testid="copy-access" onClick={copyInstructions}>
                <Icon name="copy" />{copied ? ' Copiado!' : ' Copiar instruções de acesso'}
              </button>
            </div>
          </div>
        )}
      </Card>
    </>
  )
}

/** Configurações > Administração > Cadastro (P49). */
export function AdminSignupPanel() {
  const [data] = useUsers(true)
  const [on, setOn] = useState(null)
  const [msg, setMsg] = useState(null)
  const envLocked = !!data?.signup_env_locked
  const value = on === null ? !!data?.allow_signup : on

  async function toggle(v) {
    setMsg(null); setOn(v)
    try {
      const res = await api('/api/users/allow-signup', { enabled: v }, { noRetry: true })
      const d = await res.json().catch(() => ({}))
      if (!res.ok) { setOn(!v); setMsg({ ok: false, text: d.error || 'Erro ao salvar.' }); return }
      setOn(!!d.allow_signup)
    } catch { setOn(!v); setMsg({ ok: false, text: 'Erro de conexão.' }) }
  }

  return (
    <Card icon="user" title="Cadastro" desc="Mostra “Criar conta” na tela de entrada.">
      <Toggle testId="allow-signup" checked={value && !envLocked} onChange={toggle}
        label="Permitir cadastro"
        desc={envLocked ? 'Bloqueado neste servidor (ALLOW_REGISTER=false).' : 'Desligado por padrão. Quem se cadastra vira usuário comum, não administrador.'} />
      <div className="st-note st-note--warn" role="note" data-testid="signup-warning">
        <Icon name="warn" />{' '}Ligar expõe a tela de cadastro para qualquer pessoa que acessar o endereço deste Órbita.
      </div>
      <Message msg={msg} />
    </Card>
  )
}

/** Configurações > Administração > Acesso do gateway (só leitura até o P52). */
export function AdminGatewayPanel() {
  const [g, setG] = useState(null)
  useEffect(() => { apiFetch('/api/admin/gateway').then(r => r.json()).then(setG).catch(() => {}) }, [])
  return (
    <Card icon="lock" title="Acesso do gateway" desc="Como o Mnemo, o bot do Telegram e outros consumidores falam com o Órbita (/api/ask).">
      {g === null ? <div className="st-row-desc">Carregando…</div> : (
        <div className="st-row" data-testid="gateway-legacy">
          <div className="st-row-text">
            <div className="st-row-label">Token legado</div>
            <div className="st-row-desc">{g.legacy_active ? <>ativo, termina em <code data-testid="gateway-last4">…{g.legacy_last4}</code></> : 'desativado'}</div>
          </div>
          <span className={'st-badge ' + (g.legacy_active ? 'st-badge--ok' : '')}>{g.legacy_active ? 'ativo' : 'inativo'}</span>
        </div>
      )}
      {g && g.default_model && (
        <div className="st-row" data-testid="gateway-model">
          <div className="st-row-text">
            <div className="st-row-label">Modelo padrão</div>
            <div className="st-row-desc">
              <code data-testid="gateway-default-model">{g.default_model}</code>{' '}
              {g.default_from_env ? '(definido por GATEWAY_DEFAULT_MODEL)' : '(padrão do Órbita; troque com GATEWAY_DEFAULT_MODEL)'}
            </div>
            <div className="st-row-desc" data-testid="gateway-aliases">
              Apelidos aceitos no campo model: {Object.entries(g.aliases || {}).map(([k, v]) => `${k} → ${v}`).join(' · ')}
            </div>
          </div>
        </div>
      )}
      <p className="st-row-desc" data-testid="gateway-note" style={{ marginTop: 10 }}>Tokens por consumidor virão no P52.</p>
    </Card>
  )
}
