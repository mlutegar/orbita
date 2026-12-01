import React, { useState, useEffect, useCallback } from 'react'
import { api, apiFetch } from '../api'
import { useAuthContext } from '../context/AuthContext'

/**
 * AccountPanel — painel de conta nas Configurações.
 *
 * Só aparece quando o login por DB está ativo (dbEnabled) e há usuário logado.
 * Oferece: trocar senha, sair de todos os dispositivos e — para admins —
 * gerenciar usuários (listar, criar, remover).
 */
export default function AccountPanel() {
  const { user, dbEnabled, logout } = useAuthContext()

  // Troca de senha
  const [cur, setCur] = useState('')
  const [nw, setNw] = useState('')
  const [nw2, setNw2] = useState('')
  const [pwMsg, setPwMsg] = useState(null)   // {ok, text}
  const [pwBusy, setPwBusy] = useState(false)

  // Admin: usuários
  const isAdmin = !!user?.is_admin
  const [users, setUsers] = useState(null)
  const [uMsg, setUMsg] = useState(null)
  const [nEmail, setNEmail] = useState('')
  const [nName, setNName] = useState('')
  const [nPass, setNPass] = useState('')
  const [nAdmin, setNAdmin] = useState(false)
  const [createBusy, setCreateBusy] = useState(false)

  const loadUsers = useCallback(() => {
    apiFetch('/api/users')
      .then(r => r.json())
      .then(d => { if (d.users) setUsers(d.users) })
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (dbEnabled && isAdmin) loadUsers()
  }, [dbEnabled, isAdmin, loadUsers])

  if (!dbEnabled || !user) return null

  async function changePassword(e) {
    e.preventDefault()
    setPwMsg(null)
    if (nw !== nw2) { setPwMsg({ ok: false, text: 'As senhas novas não coincidem.' }); return }
    setPwBusy(true)
    try {
      const res = await api('/api/auth/change-password',
        { current_password: cur, new_password: nw }, { noRetry: true })
      const data = await res.json()
      if (!res.ok) { setPwMsg({ ok: false, text: data.error || 'Erro ao trocar senha.' }); return }
      setPwMsg({ ok: true, text: 'Senha alterada. As outras sessões foram encerradas.' })
      setCur(''); setNw(''); setNw2('')
    } catch {
      setPwMsg({ ok: false, text: 'Erro de conexão.' })
    } finally {
      setPwBusy(false)
    }
  }

  async function createUser(e) {
    e.preventDefault()
    setUMsg(null)
    setCreateBusy(true)
    try {
      const res = await api('/api/users',
        { email: nEmail, name: nName, password: nPass, is_admin: nAdmin }, { noRetry: true })
      const data = await res.json()
      if (!res.ok) { setUMsg({ ok: false, text: data.error || 'Erro ao criar usuário.' }); return }
      setUMsg({ ok: true, text: `Usuário ${data.user.email} criado.` })
      setNEmail(''); setNName(''); setNPass(''); setNAdmin(false)
      loadUsers()
    } catch {
      setUMsg({ ok: false, text: 'Erro de conexão.' })
    } finally {
      setCreateBusy(false)
    }
  }

  async function deleteUser(u) {
    if (!window.confirm(`Remover o usuário ${u.email}? Esta ação é irreversível.`)) return
    setUMsg(null)
    try {
      const res = await api('/api/users/delete', { id: u.id }, { noRetry: true })
      const data = await res.json()
      if (!res.ok) { setUMsg({ ok: false, text: data.error || 'Erro ao remover.' }); return }
      loadUsers()
    } catch {
      setUMsg({ ok: false, text: 'Erro de conexão.' })
    }
  }

  const card = { background: 'var(--card)', padding: '16px', borderRadius: '12px' }
  const inp = { padding: '10px', fontSize: '15px' }
  const msgStyle = ok => ({
    fontSize: '13px', marginTop: '8px',
    color: ok ? '#4ade80' : '#fca5a5',
  })
  const fmtDate = s => {
    if (!s) return '—'
    try { return new Date(s).toLocaleString() } catch { return s }
  }

  return (
    <div style={card}>
      <h3 style={{ margin: '0 0 4px 0' }}>👤 Conta</h3>
      <div style={{ fontSize: '13px', color: 'var(--muted)', marginBottom: '14px' }}>
        {user.name || user.email} {isAdmin && '• admin'}
      </div>

      {/* ── Trocar senha ───────────────────────────────── */}
      <form onSubmit={changePassword} style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Trocar senha</label>
        <input className="txt" style={inp} type="password" placeholder="Senha atual"
               value={cur} onChange={e => setCur(e.target.value)} autoComplete="current-password" />
        <input className="txt" style={inp} type="password" placeholder="Nova senha (mín. 8)"
               value={nw} onChange={e => setNw(e.target.value)} autoComplete="new-password" />
        <input className="txt" style={inp} type="password" placeholder="Confirmar nova senha"
               value={nw2} onChange={e => setNw2(e.target.value)} autoComplete="new-password" />
        <button className="btn" type="submit" disabled={pwBusy || !cur || !nw}>
          {pwBusy ? 'Salvando…' : '🔑 Trocar senha'}
        </button>
        {pwMsg && <div style={msgStyle(pwMsg.ok)}>{pwMsg.text}</div>}
      </form>

      {/* ── Sessões ────────────────────────────────────── */}
      <div style={{ marginTop: '16px', display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
        <button className="btn" onClick={() => logout()}>🚪 Sair</button>
        <button className="btn" onClick={async () => {
          if (!window.confirm('Encerrar a sessão em TODOS os dispositivos?')) return
          await api('/api/auth/logout-all', {}, { noRetry: true }).catch(() => {})
          logout()
        }}>📴 Sair de todos os dispositivos</button>
      </div>

      {/* ── Admin: gerenciar usuários ──────────────────── */}
      {isAdmin && (
        <div style={{ marginTop: '20px', borderTop: '1px solid var(--border, var(--z700))', paddingTop: '16px' }}>
          <h4 style={{ margin: '0 0 10px 0' }}>Usuários</h4>

          {users && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', marginBottom: '14px' }}>
              {users.map(u => (
                <div key={u.id} style={{
                  display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                  gap: '8px', fontSize: '13px', padding: '8px 10px',
                  background: 'var(--bg, var(--z900))', borderRadius: '8px',
                }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {u.email} {u.is_admin && <span style={{ color: 'var(--t-blue)' }}>• admin</span>}
                    </div>
                    <div style={{ color: 'var(--muted)', fontSize: '11px' }}>
                      último login: {fmtDate(u.last_login_at)} · sessões: {u.active_sessions ?? 0}
                    </div>
                  </div>
                  {u.id !== user.id && (
                    <button className="btn" style={{ color: 'var(--t-red2)' }}
                            onClick={() => deleteUser(u)}>Remover</button>
                  )}
                </div>
              ))}
            </div>
          )}

          <form onSubmit={createUser} style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Criar usuário</label>
            <input className="txt" style={inp} type="email" placeholder="e-mail"
                   value={nEmail} onChange={e => setNEmail(e.target.value)} />
            <input className="txt" style={inp} type="text" placeholder="nome (opcional)"
                   value={nName} onChange={e => setNName(e.target.value)} />
            <input className="txt" style={inp} type="password" placeholder="senha (mín. 8)"
                   value={nPass} onChange={e => setNPass(e.target.value)} autoComplete="new-password" />
            <label style={{ fontSize: '13px' }}>
              <input type="checkbox" checked={nAdmin} onChange={e => setNAdmin(e.target.checked)} />
              {' '}administrador
            </label>
            <button className="btn" type="submit" disabled={createBusy || !nEmail || !nPass}>
              {createBusy ? 'Criando…' : '➕ Criar usuário'}
            </button>
          </form>
          {uMsg && <div style={msgStyle(uMsg.ok)}>{uMsg.text}</div>}
        </div>
      )}
    </div>
  )
}
