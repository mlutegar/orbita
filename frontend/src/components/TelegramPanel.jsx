import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { useUiActions } from '../context/UiActionsContext'
import Icon from './Icon'
import { Card, Row, Toggle, Field, Message } from './settings/ui'

function fmt(ts) {
  if (!ts) return '—'
  try { return new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'medium' }) } catch { return '—' }
}

const AUDIT_LABEL = {
  ignored: 'Contato de chat não autorizado (ignorado)', linked: 'Chat vinculado', unlinked: 'Chat desvinculado',
  connected: 'Bot conectado', disconnected: 'Bot desconectado', send_prompt: 'Prompt enviado a uma aba',
  create_tab: 'Aba criada', stop_tab: 'Aba parada', stop_bg: 'Tarefa em segundo plano parada',
  permission_allow: 'Permissão aprovada', permission_deny: 'Permissão negada', mobile_link: 'Link do celular enviado',
  pair_fail: 'Código de vinculação errado',
}

/** Configurações → "Telegram" (P42): conectar o bot, vincular o chat, avisos e silêncio. */
export default function TelegramPanel() {
  const { invoke } = useUiActions()
  const [st, setSt] = useState(null)
  const [token, setToken] = useState('')
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const timer = useRef(null)

  const load = useCallback(async () => {
    try {
      const r = await apiFetch('/api/telegram/status')
      if (r.ok) setSt(await r.json())
      else if (r.status === 403) setMsg({ ok: false, text: 'Só administradores podem configurar o Telegram.' })
    } catch { /* offline: tenta de novo no próximo ciclo */ }
  }, [])

  useEffect(() => {
    load()
    timer.current = setInterval(load, 3000)
    return () => clearInterval(timer.current)
  }, [load])

  async function call(path, body, okText) {
    setBusy(true); setMsg(null)
    try {
      const r = await api(path, body || {}, { noRetry: true, timeout: 20000 })
      const j = await r.json().catch(() => ({}))
      if (j.status) setSt(j.status)
      if (!r.ok) setMsg({ ok: false, text: j.error || 'Não foi possível concluir.' })
      else if (okText) setMsg({ ok: true, text: okText })
      return r.ok
    } catch { setMsg({ ok: false, text: 'Sem resposta do Órbita.' }); return false }
    finally { setBusy(false) }
  }

  async function connect() {
    if (await call('/api/telegram/connect', { token }, 'Bot conectado. Agora vincule o seu chat.')) setToken('')
  }
  async function unlink() {
    const ok = await invoke('confirm', { title: 'Desvincular chat', danger: true, confirmLabel: 'Desvincular',
      message: 'O bot deixa de obedecer a este chat. Para voltar, é preciso vincular de novo com um código.' })
    if (ok) call('/api/telegram/unlink', {}, 'Chat desvinculado.')
  }
  async function disconnect() {
    const ok = await invoke('confirm', { title: 'Remover o bot', danger: true, confirmLabel: 'Remover',
      message: 'O token é apagado deste computador e o chat é desvinculado.' })
    if (ok) call('/api/telegram/disconnect', {}, 'Bot removido.')
  }
  // atualização otimista: o toggle responde na hora; o servidor confirma (ou corrige) em seguida
  const setNotify = (k, v) => { setSt(s => ({ ...s, notify: { ...s.notify, [k]: v } })); return call('/api/telegram/settings', { notify: { [k]: v } }) }
  const setQuiet = (patch) => { setSt(s => ({ ...s, quiet: { ...s.quiet, ...patch } })); return call('/api/telegram/settings', { quiet: patch }) }

  if (!st) return <Card title="Telegram" desc="Carregando…"><Message msg={msg} /></Card>

  const status = !st.token_set ? ['Sem bot', '']
    : !st.enabled ? ['Desligado', '']
    : st.connected ? ['Conectado', 'ok'] : ['Conectando…', '']

  return (
    <>
      <Card icon="send" title="Telegram" desc="Controle o Órbita pelo Telegram, por texto ou áudio, e receba avisos quando uma aba termina.">
        <Row label="Status" desc={st.token_set ? `Bot @${st.bot_username || '?'} · último contato ${fmt(st.last_contact)}` : 'Nenhum bot conectado.'}>
          <span className={'st-badge' + (status[1] ? ' st-badge--ok' : '')} data-testid="tg-status">{status[0]}</span>
        </Row>
        {st.last_error && <div className="st-msg err" data-testid="tg-error">{st.last_error}</div>}
        <Message msg={msg} />
        <div className="st-row-desc" style={{ marginTop: 6 }}>
          Um bot do Telegram só pode ser lido por <b>uma</b> instância do Órbita. Se você usa o Órbita em outro
          computador, conecte lá outro bot (ou desligue aqui).
        </div>
      </Card>

      {!st.token_set && (
        <Card icon="bot" title="1. Criar e conectar o bot" desc="Leva 1 minuto e é grátis.">
          <ol className="st-row-desc" style={{ paddingLeft: 18, lineHeight: 1.6 }}>
            <li>No Telegram, abra <a href="https://t.me/BotFather" target="_blank" rel="noreferrer">@BotFather</a>.</li>
            <li>Envie <code>/newbot</code>, escolha um nome e um usuário que termine em <code>bot</code>.</li>
            <li>O BotFather responde com o <b>token</b> (algo como <code>123456789:AAH…</code>). Copie e cole abaixo.</li>
          </ol>
          <Field label="Token do bot">
            <input className="txt" data-testid="tg-token" type="password" autoComplete="off" spellCheck="false"
              placeholder="123456789:AAH…" value={token} onChange={e => setToken(e.target.value)} />
          </Field>
          <button className="st-btn" data-testid="tg-connect" disabled={busy || !token.trim()} onClick={connect}><Icon name="plug" /> Conectar</button>
        </Card>
      )}

      {st.token_set && !st.linked && (
        <Card icon="link" title="2. Vincular o seu chat" desc="Só o chat vinculado consegue mandar comandos. Qualquer outro é ignorado.">
          {st.pairing ? (
            <>
              <div style={{ fontSize: 34, letterSpacing: 6, fontWeight: 700, margin: '8px 0' }} data-testid="tg-code">{st.pairing.code}</div>
              <div className="st-row-desc">
                No Telegram, abra o seu bot <b>@{st.bot_username}</b> e envie: <code>/vincular {st.pairing.code}</code>.
                O código vale {Math.max(1, Math.round(st.pairing.expires_in / 60))} min e só funciona uma vez.
              </div>
            </>
          ) : (
            <button className="st-btn" data-testid="tg-pair" disabled={busy || !st.enabled} onClick={() => call('/api/telegram/pair')}><Icon name="link" /> Gerar código de vinculação</button>
          )}
        </Card>
      )}

      {st.token_set && st.linked && (
        <Card icon="chat" title="Chat vinculado" desc={`Vinculado em ${fmt(st.linked_at)}. Mande /ajuda ao bot para ver o que dá para pedir.`}>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button className="st-btn st-btn--sm" data-testid="tg-test" disabled={busy} onClick={() => call('/api/telegram/test', {}, 'Mensagem de teste enviada.')}><Icon name="send" /> Enviar teste</button>
            <button className="st-btn st-btn--sm st-btn--danger" data-testid="tg-unlink" disabled={busy} onClick={unlink}><Icon name="x" /> Desvincular</button>
          </div>
        </Card>
      )}

      {st.token_set && (
        <Card icon="bell" title="Avisos automáticos" desc="O que o bot manda sozinho para o seu chat.">
          <Toggle testId="tg-on" checked={st.enabled} onChange={v => { setSt(s => ({ ...s, enabled: v })); call('/api/telegram/enable', { enabled: v }) }}
            label="Bot ligado" desc="Desligado, o Órbita para de ler o Telegram." />
          <Toggle testId="tg-n-done" checked={st.notify.done} onChange={v => setNotify('done', v)} label="Aba terminou" desc="Com resumo de 2 linhas e o botão “Ver resposta”." />
          <Toggle testId="tg-n-perm" checked={st.notify.permission} onChange={v => setNotify('permission', v)} label="Claude pediu permissão" desc="Com os botões Aprovar e Negar." />
          <Toggle testId="tg-n-err" checked={st.notify.error} onChange={v => setNotify('error', v)} label="Erro numa aba" />
          <Toggle testId="tg-n-bg" checked={st.notify.bg} onChange={v => setNotify('bg', v)} label="Tarefa em segundo plano terminou" desc="Desligado por padrão." />
          <Toggle testId="tg-quiet" checked={st.quiet.enabled} onChange={v => setQuiet({ enabled: v })}
            label="Silêncio entre horários" desc="Os avisos ficam retidos e chegam juntos quando o silêncio termina." />
          {st.quiet.enabled && (
            <Row label="Das / até">
              <span style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                <input className="txt" type="time" data-testid="tg-quiet-start" style={{ width: 110 }} value={st.quiet.start} onChange={e => e.target.value && setQuiet({ start: e.target.value })} />
                <input className="txt" type="time" data-testid="tg-quiet-end" style={{ width: 110 }} value={st.quiet.end} onChange={e => e.target.value && setQuiet({ end: e.target.value })} />
              </span>
            </Row>
          )}
        </Card>
      )}

      {st.token_set && st.audit && st.audit.length > 0 && (
        <Card icon="clock" title="Atividade recente" desc="Registro de auditoria: o que foi feito, sem o conteúdo das mensagens.">
          {st.audit.slice().reverse().map((a, i) => (
            <div key={i} className="st-row-desc" data-testid="tg-audit-row">
              {fmt(a.ts)} · {AUDIT_LABEL[a.action] || a.action}{a.chat_id ? ` (id ${a.chat_id})` : ''}{a.tab ? ` · ${a.tab}` : ''}
            </div>
          ))}
        </Card>
      )}

      {st.token_set && (
        <Card danger title="Remover o bot" desc="Apaga o token deste computador e desvincula o chat.">
          <button className="st-btn st-btn--danger" data-testid="tg-disconnect" disabled={busy} onClick={disconnect}><Icon name="trash" /> Remover bot</button>
        </Card>
      )}
    </>
  )
}
