import React, { useState } from 'react'
import { api } from '../api'
import { useAuthContext } from '../context/AuthContext'
import { useUiActions } from '../context/UiActionsContext'
import { Card, Row, Field, Message } from './settings/ui'
import Icon from './Icon'

/**
 * AccountPanel — Configurações > Conta: só o usuário logado.
 * E-mail, nome, trocar senha, Sair e Sair de todos os dispositivos.
 * (A administração de usuários fica numa tela própria: menu ⋯ > Administração > Usuários.)
 */
export default function AccountPanel() {
  const { user, dbEnabled, logout } = useAuthContext()
  const { invoke } = useUiActions()

  const [cur, setCur] = useState('')
  const [nw, setNw] = useState('')
  const [nw2, setNw2] = useState('')
  const [pwMsg, setPwMsg] = useState(null)   // {ok, text}
  const [pwBusy, setPwBusy] = useState(false)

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

  async function logoutAll() {
    const ok = await invoke('confirm', {
      title: 'Sair de todos os dispositivos?', danger: true, confirmLabel: 'Sair de todos',
      message: 'A sessão será encerrada em todos os aparelhos, inclusive neste.',
    })
    if (!ok) return
    await api('/api/auth/logout-all', {}, { noRetry: true }).catch(() => {})
    logout()
  }

  return (
    <>
      <Card title="Meu usuário" desc="Os dados da conta com a qual você entrou.">
        <Row label="E-mail"><span className="st-ellipsis" data-testid="account-email" style={{ display: 'block', maxWidth: 240 }}>{user.email}</span></Row>
        <Row label="Nome"><span className="st-ellipsis" style={{ display: 'block', maxWidth: 240 }}>{user.name || '—'}</span></Row>
        {user.is_admin && <Row label="Papel"><span className="st-badge">administrador</span></Row>}
      </Card>

      <Card title="Trocar senha" desc="Ao trocar, as outras sessões são encerradas.">
        <form onSubmit={changePassword} style={{ display: 'flex', flexDirection: 'column' }}>
          <Field label="Senha atual">
            <input className="txt" type="password" value={cur} onChange={e => setCur(e.target.value)} autoComplete="current-password" />
          </Field>
          <Field label="Nova senha (mín. 8)">
            <input className="txt" type="password" value={nw} onChange={e => setNw(e.target.value)} autoComplete="new-password" />
          </Field>
          <Field label="Confirmar nova senha">
            <input className="txt" type="password" value={nw2} onChange={e => setNw2(e.target.value)} autoComplete="new-password" />
          </Field>
          <div className="st-actions">
            <button className="st-btn st-btn--primary" type="submit" disabled={pwBusy || !cur || !nw}>
              {pwBusy ? 'Salvando…' : <><Icon name="key" />{" Trocar senha"}</>}
            </button>
          </div>
          <Message msg={pwMsg} />
        </form>
      </Card>

      <Card danger title="Sessão" desc="Sair encerra a sessão só neste aparelho; “todos” encerra em qualquer aparelho conectado.">
        <div className="st-actions" style={{ marginTop: 0 }}>
          <button className="st-btn st-btn--danger" data-testid="account-logout" onClick={() => logout()}><Icon name="logout" /> Sair</button>
          <button className="st-btn st-btn--danger" data-testid="account-logout-all" onClick={logoutAll}><Icon name="offline" /> Sair de todos os dispositivos</button>
        </div>
      </Card>
    </>
  )
}
