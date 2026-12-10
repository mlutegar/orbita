// Brain-P3 — Configurações → "Tailscale Connect".
// Só mostra botões que funcionam no contexto atual: ações de controle exigem o app instalado NO MESMO computador
// (o backend recusa o resto). Em navegador/PWA/servidor o painel vira guia + links oficiais.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { Card, Row } from './settings/ui'
import Icon from './Icon'
import { copyToClipboard } from '../utils/clipboard'

const j = async (r) => { const d = await r.json().catch(() => ({})); return { ok: r.ok, status: r.status, ...d } }
const OS_LABEL = { win32: 'Windows', darwin: 'macOS', linux: 'Linux' }
const TONE = {
  connected: 'ic-ok', connecting: 'ic-warn', needs_auth: 'ic-warn', disconnected: 'ic-muted', not_installed: 'ic-muted',
  service_unavailable: 'ic-err', permission_denied: 'ic-err', unverifiable: 'ic-warn', error: 'ic-err', unsupported: 'ic-muted',
}
const STEP_LABEL = {
  install: 'Tailscale instalado', service: 'Serviço ativo', login: 'Conta autenticada', connected: 'Conectado à rede',
  peer: 'Dispositivo na sua rede', peer_online: 'Dispositivo online', ping: 'Caminho de rede (ping)', orbita: 'Órbita responde na porta',
}
const fmtTime = (ts) => { try { return new Date(ts * 1000).toLocaleTimeString('pt-BR') } catch { return '—' } }
const fmtSeen = (s) => { if (!s || s.startsWith('0001')) return '—'; try { return new Date(s).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '—' } }

const GUIDE = (L) => [
  { t: '1. Instale o Tailscale no computador que você quer acessar', d: <>Baixe o instalador oficial em <a href={L.download} target="_blank" rel="noopener noreferrer">tailscale.com/download</a>. O Órbita não instala nada por você.</> },
  { t: '2. Entre na sua conta Tailscale', d: 'Abra o Tailscale e faça login com a sua conta. O login acontece no site oficial; o Órbita nunca vê sua senha.' },
  { t: '3. Conecte o computador à sua rede privada', d: 'Use “Conectar Tailscale” aqui (app instalado neste computador) ou o próprio aplicativo do Tailscale. Seus ajustes atuais são preservados.' },
  { t: '4. Instale o Tailscale no celular ou segundo computador', d: <>Android: <a href={L.android} target="_blank" rel="noopener noreferrer">Google Play</a> · iPhone: <a href={L.ios} target="_blank" rel="noopener noreferrer">App Store</a> · Computador: <a href={L.download} target="_blank" rel="noopener noreferrer">download</a>.</> },
  { t: '5. Entre na mesma rede privada', d: 'Use a mesma conta (ou convide o aparelho para a mesma rede no painel do Tailscale). Confirme que ele aparece em “Meus dispositivos”.' },
  { t: '6. Identifique o endereço Tailscale do computador', d: 'Copie o endereço de acesso mostrado acima (IP 100.x ou nome MagicDNS).' },
  { t: '7. Configure o acesso ao Órbita', d: 'O Órbita escuta em todas as interfaces e continua exigindo login/token. Conectar o Tailscale NÃO libera o firewall: se a porta não responder, libere-a manualmente só para a rede Tailscale.' },
  { t: '8. Teste a conexão', d: 'No outro aparelho, abra o endereço copiado no navegador. Ou, aqui, escolha o dispositivo e use “Diagnosticar”.' },
  { t: '9. Problemas?', d: 'Use “Diagnosticar conexão”. O computador remoto precisa estar ligado, sem suspender, com o Tailscale conectado e o Órbita aberto.' },
]

export default function TailscaleConnect() {
  const [st, setSt] = useState(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState(null)
  const [diag, setDiag] = useState(null)
  const [sel, setSel] = useState('')
  const [showGuide, setShowGuide] = useState(false)
  const [copied, setCopied] = useState('')
  const poll = useRef(null)

  const load = useCallback(async () => {
    try { const r = await j(await apiFetch('/api/tailscale/status')); if (r.status === 403) setSt({ denied: true, error: r.error }); else setSt(r) }
    catch { setSt({ state: 'unverifiable', label: 'Estado não verificável', message: 'Sem resposta do Órbita.', local: false, links: {} }) }
  }, [])
  useEffect(() => { load() }, [load])

  // Enquanto o login/conexão está em andamento, acompanha o resultado (a cada 2,5 s).
  const jobRunning = st?.job?.state === 'running'
  useEffect(() => {
    if (!jobRunning) return undefined
    poll.current = setInterval(load, 2500)
    return () => clearInterval(poll.current)
  }, [jobRunning, load])

  if (!st) return <Card icon="link" title="Tailscale Connect" desc="Verificando…" testId="ts-card" />
  if (st.denied) return <Card icon="link" title="Tailscale Connect" testId="ts-card"><div className="st-msg err" role="status">{st.error || 'Apenas o administrador usa o Tailscale Connect.'}</div></Card>

  const L = st.links || {}
  const local = !!st.local
  const state = st.state
  const me = st.self
  const job = st.job || {}
  const onlinePeers = (st.peers || []).filter(p => p.online)

  async function act(key, path, body) {
    setBusy(key); setMsg(null)
    const r = await api(path, body || {}, { noRetry: true, timeout: 40000 }).then(j).catch(() => ({ ok: false, error: 'Sem resposta do Órbita.' }))
    setBusy('')
    return r
  }
  async function connect() {
    const r = await act('connect', '/api/tailscale/connect')
    if (!r.ok) setMsg({ ok: false, text: r.error || 'Não foi possível conectar.' })
    await load()
  }
  async function openApp() {
    const r = await act('open', '/api/tailscale/open-app')
    setMsg(r.ok ? { ok: true, text: 'Abrindo o aplicativo do Tailscale…' } : { ok: false, text: r.error || 'Não foi possível abrir.' })
  }
  async function diagnose() {
    const r = await act('diag', '/api/tailscale/diagnose', sel ? { ip: sel } : {})
    if (r.ok) setDiag(r); else setMsg({ ok: false, text: r.error || 'Falha no diagnóstico.' })
  }
  async function cancel() { await act('cancel', '/api/tailscale/connect/cancel'); load() }
  async function copy(text, key) {
    if (await copyToClipboard(text)) { setCopied(key); setTimeout(() => setCopied(''), 1800) }
  }

  const peerAddr = (p) => `http://${p.ip}:${st.port}/`
  const authUrl = st.auth_url || job.auth_url

  return (
    <>
      <Card icon="link" title="Tailscale Connect" testId="ts-card"
        desc="Acesse seus computadores de qualquer lugar pela sua rede privada Tailscale. É um complemento: Cloudflare Tunnel e o pareamento por QR continuam funcionando.">
        <div className="ts-state" data-testid="ts-state" data-state={state}>
          <Icon name={state === 'connected' ? 'dot-ok' : state === 'connecting' || state === 'needs_auth' ? 'working' : TONE[state] === 'ic-err' ? 'dot-err' : 'dot'} />
          <b>{st.label}</b>
        </div>
        {st.message && <div className="st-row-desc" data-testid="ts-message">{st.message}</div>}
        {!local && <div className="st-msg err" role="note" data-testid="ts-remote-note">
          Este acesso não é o do próprio computador. Por segurança, o Órbita não controla o Tailscale de quem acessa por navegador, PWA ou servidor (VPS).
          Abra o aplicativo oficial do Tailscale no aparelho e siga o guia.</div>}

        {local && (
          <>
            <Row label="Sistema operacional"><span data-testid="ts-os">{OS_LABEL[st.platform] || st.platform || '—'}</span></Row>
            <Row label="Tailscale"><span data-testid="ts-installed">{st.installed ? `Instalado${st.version ? ' · v' + st.version : ''}` : 'Não encontrado'}</span></Row>
            {me && <Row label="Dispositivo"><span data-testid="ts-name">{me.name || '—'}</span></Row>}
            {me?.ip && <Row label="IP Tailscale"><code data-testid="ts-ip">{me.ip}</code></Row>}
            {st.tailnet_suffix && <Row label="Rede privada" desc="Sufixo MagicDNS da sua rede."><span data-testid="ts-tailnet">{st.tailnet_suffix}</span></Row>}
            <Row label="Última verificação"><span data-testid="ts-checked">{fmtTime(st.checked_at)}</span></Row>
          </>
        )}

        {job.state === 'running' && (
          <div className="st-msg ok" role="status" data-testid="ts-job">
            Conectando… {authUrl ? 'Conclua o login na página oficial do Tailscale.' : 'aguardando o Tailscale.'}
          </div>
        )}
        {['failed', 'timeout'].includes(job.state) && job.error && <div className="st-msg err" role="status" data-testid="ts-job-error">{job.error}</div>}
        {authUrl && state !== 'connected' && (
          <div style={{ margin: '8px 0' }}>
            <a className="confirm-btn" href={authUrl} target="_blank" rel="noopener noreferrer" data-testid="ts-auth-link"><Icon name="external" /> Entrar na conta Tailscale</a>
          </div>
        )}
        {msg && <div className={'st-msg ' + (msg.ok ? 'ok' : 'err')} role="status" data-testid="ts-msg">{msg.text}</div>}

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 10 }}>
          {local && !st.installed && L.download && <a className="confirm-btn" href={L.download} target="_blank" rel="noopener noreferrer" data-testid="ts-download"><Icon name="download" /> Baixar Tailscale</a>}
          {!local && L.download && <a className="confirm-btn" href={L.download} target="_blank" rel="noopener noreferrer" data-testid="ts-download"><Icon name="download" /> Baixar Tailscale</a>}
          {local && st.installed && st.can_open_app && <button className="confirm-btn" disabled={!!busy} onClick={openApp} data-testid="ts-open"><Icon name="external" /> Abrir Tailscale</button>}
          {local && st.installed && ['disconnected', 'needs_auth'].includes(state) && job.state !== 'running' &&
            <button className="confirm-btn" disabled={!!busy} onClick={connect} data-testid="ts-connect"><Icon name="power" /> {busy === 'connect' ? 'Conectando…' : 'Conectar Tailscale'}</button>}
          {local && job.state === 'running' && <button className="confirm-btn" disabled={busy === 'cancel'} onClick={cancel} data-testid="ts-cancel">Cancelar</button>}
          {local && <button className="confirm-btn" disabled={!!busy} onClick={load} data-testid="ts-refresh"><Icon name="refresh" /> Verificar status</button>}
          {local && st.address && <button className="confirm-btn" onClick={() => copy(st.address, 'addr')} data-testid="ts-copy"><Icon name="copy" /> {copied === 'addr' ? 'Copiado' : 'Copiar endereço de acesso'}</button>}
          {local && st.installed && <button className="confirm-btn" disabled={!!busy} onClick={diagnose} data-testid="ts-diagnose"><Icon name="stethoscope" /> {busy === 'diag' ? 'Diagnosticando…' : 'Diagnosticar conexão'}</button>}
          <button className="confirm-btn" onClick={() => setShowGuide(v => !v)} data-testid="ts-guide-toggle"><Icon name="help" /> {showGuide ? 'Fechar guia' : 'Abrir guia'}</button>
        </div>
        {local && st.address && <div className="st-row-desc" style={{ marginTop: 6 }}>Endereço deste computador: <code data-testid="ts-address">{st.address}</code>. Só funciona se o computador estiver ligado e o Órbita aberto; o login do Órbita continua obrigatório.</div>}
      </Card>

      {diag && (
        <Card icon="stethoscope" title="Diagnóstico" testId="ts-diag" desc="Somente leitura: o Órbita não altera rede, DNS, firewall nem o Tailscale.">
          <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {diag.steps.map(s => (
              <li key={s.id} data-testid={`ts-step-${s.id}`} data-ok={s.ok} style={{ padding: '6px 0' }}>
                <Icon name={s.ok ? 'done' : 'error'} /> {STEP_LABEL[s.id] || s.id}
                {!s.ok && s.help && <div className="st-row-desc">{s.help}</div>}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {local && state === 'connected' && (
        <Card icon="laptop" title="Meus dispositivos" testId="ts-devices"
          desc="Lidos do próprio Tailscale (somente os da sua rede). O Órbita não varre a rede: só testa o dispositivo que você escolher.">
          {(st.peers || []).length === 0 && <div className="st-row-desc">Nenhum outro dispositivo na sua rede ainda.</div>}
          {(st.peers || []).map(p => (
            <Row key={p.ip} label={<span><Icon name={p.online ? 'dot-ok' : 'dot'} /> {p.name}</span>}
              desc={`${p.os || '—'} · ${p.ip}${p.dns ? ' · ' + p.dns : ''} · ${p.online ? 'online' : 'offline · visto ' + fmtSeen(p.last_seen)}`}>
              <button className="confirm-btn" onClick={() => copy(peerAddr(p), p.ip)} data-testid="ts-peer-copy"><Icon name="copy" /> {copied === p.ip ? 'Copiado' : 'Copiar'}</button>
              <button className="confirm-btn" disabled={!!busy} data-testid="ts-peer-test"
                onClick={() => { setSel(p.ip); setBusy('diag'); api('/api/tailscale/diagnose', { ip: p.ip }, { noRetry: true, timeout: 40000 }).then(j).then(r => { setBusy(''); if (r.ok) setDiag(r) }).catch(() => setBusy('')) }}>
                Testar
              </button>
            </Row>
          ))}
          {onlinePeers.length === 0 && (st.peers || []).length > 0 && <div className="st-row-desc">Todos os outros dispositivos estão offline.</div>}
        </Card>
      )}

      {showGuide && (
        <Card icon="help" title="Guia: acessar seus computadores com Tailscale" testId="ts-guide">
          <ol style={{ paddingLeft: 18, margin: 0 }}>
            {GUIDE(L).map(g => <li key={g.t} style={{ marginBottom: 8, listStyle: 'none', marginLeft: -18 }}><b>{g.t}</b><div className="st-row-desc">{g.d}</div></li>)}
          </ol>
          <div className="st-row-desc" style={{ marginTop: 8 }}>
            Documentação: <a href={L.cli} target="_blank" rel="noopener noreferrer">CLI</a> · <a href={L.up} target="_blank" rel="noopener noreferrer">tailscale up</a> · <a href={L.tailscaled} target="_blank" rel="noopener noreferrer">tailscaled</a> · <a href={L.web} target="_blank" rel="noopener noreferrer">interface web do dispositivo</a>.
            No Linux o Tailscale não tem aplicativo gráfico: use a CLI/serviço (`tailscaled`) ou a interface web.
          </div>
        </Card>
      )}
    </>
  )
}
