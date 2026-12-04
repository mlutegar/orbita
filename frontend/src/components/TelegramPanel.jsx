import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { useUiActions } from '../context/UiActionsContext'
import Icon from './Icon'
import { Card, Row, Toggle, Field, Message } from './settings/ui'
import TelegramMemory from './TelegramMemory'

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
  // P46: seção "Inteligência" (o token do gateway nunca volta da API; o campo só envia um novo valor)
  const [ai, setAi] = useState(null)        // { provider, url, model } em edição
  const [aiToken, setAiToken] = useState('')
  const [aiTest, setAiTest] = useState(null)
  // P47: desvincular / remover o bot pergunta se a memória vai junto (padrão: apagar)
  const [ask, setAsk] = useState(null)       // null | 'unlink' | 'disconnect'
  const [delMem, setDelMem] = useState(true)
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
  function openAsk(kind) { setDelMem(true); setAsk(kind) }
  async function confirmAsk() {
    const kind = ask
    setAsk(null)
    if (kind === 'unlink') await call('/api/telegram/unlink', { delete_memory: delMem }, delMem ? 'Chat desvinculado e memória apagada.' : 'Chat desvinculado. A memória foi mantida.')
    else await call('/api/telegram/disconnect', { delete_memory: delMem }, delMem ? 'Bot removido e memória apagada.' : 'Bot removido. A memória foi mantida.')
  }
  // atualização otimista: o toggle responde na hora; o servidor confirma (ou corrige) em seguida
  const setNotify = (k, v) => { setSt(s => ({ ...s, notify: { ...s.notify, [k]: v } })); return call('/api/telegram/settings', { notify: { [k]: v } }) }
  const setQuiet = (patch) => { setSt(s => ({ ...s, quiet: { ...s.quiet, ...patch } })); return call('/api/telegram/settings', { quiet: patch }) }

  useEffect(() => {
    if (st && !ai) setAi({ provider: st.ai?.provider || 'gateway', url: st.ai?.url || '', model: st.ai?.model || '', fallback_model: st.ai?.fallback_model || '' })
  }, [st, ai])

  async function saveAi() {
    const body = { provider: ai.provider, url: ai.url, model: ai.model, fallback_model: ai.fallback_model }
    if (aiToken.trim()) body.token = aiToken.trim()
    const ok = await call('/api/telegram/settings', { ai: body }, 'Inteligência salva.')
    if (ok) setAiToken('')
    return ok
  }
  async function clearAiToken() {
    const ok = await invoke('confirm', { title: 'Apagar token do gateway', danger: true, confirmLabel: 'Apagar',
      message: 'O token do gateway Orbita é apagado deste computador. O bot passa a usar o Claude Code local.' })
    if (ok) call('/api/telegram/settings', { ai: { clear_token: true } }, 'Token apagado.')
  }
  async function testAi() {
    setAiTest({ running: true })
    if (aiToken.trim() || ai.url !== (st.ai?.url || '') || ai.model !== (st.ai?.model || '') || ai.fallback_model !== (st.ai?.fallback_model || '')) { if (!(await saveAi())) { setAiTest(null); return } }
    try {
      const r = await api('/api/telegram/ai-test', {}, { noRetry: true, timeout: 150000 })
      const j = await r.json().catch(() => ({}))
      setAiTest(j.test || { ok: false, error: j.error || 'Sem resposta do Órbita.' })
    } catch { setAiTest({ ok: false, error: 'Sem resposta do Órbita.' }) }
  }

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

      {ai && (
        <Card icon="bot" title="Inteligência" desc="Quem entende o que você escreve no Telegram. O Gateway Orbita é bem mais preciso; o Claude Code local é o plano B e também entra sozinho se o gateway falhar.">
          <Field label="Provedor">
            <select className="txt" data-testid="tg-ai-provider" value={ai.provider} onChange={e => setAi({ ...ai, provider: e.target.value })}>
              <option value="gateway">Gateway Orbita (padrão quando há token)</option>
              <option value="local">Claude Code local (claude -p)</option>
            </select>
          </Field>
          <Field label="URL base">
            <input className="txt" data-testid="tg-ai-url" spellCheck="false" placeholder={st.ai?.url_effective || 'https://orbita.mlutegar.com'} value={ai.url} onChange={e => setAi({ ...ai, url: e.target.value })} />
          </Field>
          <Field label="Token do gateway">
            <input className="txt" data-testid="tg-ai-token" type="password" autoComplete="new-password" spellCheck="false"
              placeholder={st.ai?.token_set ? 'Token salvo (digite para trocar)' : st.ai?.token_env ? 'Usando ORBITA_GATEWAY_TOKEN do ambiente' : 'Cole o token'}
              value={aiToken} onChange={e => setAiToken(e.target.value)} />
          </Field>
          <Field label="Modelo para interpretar comandos">
            <input className="txt" data-testid="tg-ai-model" spellCheck="false" placeholder={st.ai?.model_effective || 'haiku'} value={ai.model} onChange={e => setAi({ ...ai, model: e.target.value })} />
          </Field>
          <Field label="Modelo de reserva (se falhar duas vezes)">
            <input className="txt" data-testid="tg-ai-fallback-model" spellCheck="false" placeholder={st.ai?.fallback_model_effective || 'sonnet'} value={ai.fallback_model} onChange={e => setAi({ ...ai, fallback_model: e.target.value })} />
            <div className="st-row-desc">Aceita apelidos (haiku, sonnet, opus) ou o nome completo do modelo.</div>
          </Field>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <button className="st-btn st-btn--sm" data-testid="tg-ai-save" disabled={busy} onClick={saveAi}><Icon name="check" /> Salvar</button>
            <button className="st-btn st-btn--sm" data-testid="tg-ai-test" disabled={busy || aiTest?.running} onClick={testAi}><Icon name="zap" /> Testar</button>
            {st.ai?.token_set && <button className="st-btn st-btn--sm st-btn--danger" data-testid="tg-ai-clear" disabled={busy} onClick={clearAiToken}><Icon name="trash" /> Apagar token</button>}
            <span className="st-row-desc" data-testid="tg-ai-mode">Em uso agora: {st.ai?.effective === 'gateway' ? 'Gateway Orbita' : 'Claude Code local'}</span>
          </div>
          {aiTest && (aiTest.running
            ? <div className="st-row-desc" data-testid="tg-ai-result">Testando…</div>
            : <div className={'st-msg ' + (aiTest.ok ? 'ok' : 'err')} data-testid="tg-ai-result">
                {aiTest.ok ? `Funcionou (${(aiTest.ms / 1000).toFixed(1)} s).` : `${aiTest.error || 'Falhou.'} (${(aiTest.ms / 1000 || 0).toFixed(1)} s)`}
              </div>)}
        </Card>
      )}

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
            <button className="st-btn st-btn--sm st-btn--danger" data-testid="tg-unlink" disabled={busy} onClick={() => openAsk('unlink')}><Icon name="x" /> Desvincular</button>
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

      {st.token_set && <TelegramMemory />}

      {ask && (
        <Card danger testId="tg-ask" title={ask === 'unlink' ? 'Desvincular o chat?' : 'Remover o bot?'}
          desc={ask === 'unlink' ? 'O bot deixa de obedecer a este chat. Para voltar, é preciso vincular de novo com um código.'
            : 'O token é apagado deste computador e o chat é desvinculado.'}>
          <label className="st-row st-row--click">
            <div className="st-row-text">
              <div className="st-row-label">Apagar também a memória e o histórico do bot</div>
              <div className="st-row-desc">Recomendado. Se mantiver, o que o bot aprendeu volta a valer ao vincular o mesmo chat de novo.</div>
            </div>
            <input type="checkbox" role="switch" className="st-switch" data-testid="tg-ask-delmem" checked={delMem} onChange={e => setDelMem(e.target.checked)} />
          </label>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
            <button className="st-btn st-btn--danger" data-testid="tg-ask-ok" disabled={busy} onClick={confirmAsk}><Icon name="check" /> {ask === 'unlink' ? 'Desvincular' : 'Remover'}</button>
            <button className="st-btn" data-testid="tg-ask-cancel" onClick={() => setAsk(null)}><Icon name="x" /> Cancelar</button>
          </div>
        </Card>
      )}

      {st.token_set && (
        <Card danger title="Remover o bot" desc="Apaga o token deste computador e desvincula o chat.">
          <button className="st-btn st-btn--danger" data-testid="tg-disconnect" disabled={busy} onClick={() => openAsk('disconnect')}><Icon name="trash" /> Remover bot</button>
        </Card>
      )}
    </>
  )
}
