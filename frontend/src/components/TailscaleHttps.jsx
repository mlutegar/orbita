// P10.1.49 — Configurações › Tailscale: estado do HTTPS (Serve) e passos para o microfone no celular.
// Só leitura: o Órbita nunca executa estes comandos.
import React, { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../api'
import { useUiActions } from '../context/UiActionsContext'
import { copyToClipboard } from '../utils/clipboard'
import { Card } from './settings/ui'
import Icon from './Icon'

function Cmd({ text, testId }) {
  const [done, setDone] = useState(false)
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'center', margin: '4px 0' }}>
      <code data-testid={testId} style={{ flex: 1, minWidth: 0, fontSize: 12, wordBreak: 'break-all' }}>{text}</code>
      <button className="confirm-btn" style={{ padding: '4px 10px', fontSize: 12 }}
        onClick={async () => { if (await copyToClipboard(text)) { setDone(true); setTimeout(() => setDone(false), 1500) } }}>
        <Icon name="copy" /> {done ? 'Copiado' : 'Copiar'}
      </button>
    </div>
  )
}

export default function TailscaleHttps() {
  const { invoke } = useUiActions()
  const [info, setInfo] = useState(null)
  const load = useCallback(() => {
    apiFetch('/api/https-access').then(r => (r.ok ? r.json() : Promise.reject())).then(setInfo).catch(() => setInfo({ state: 'unavailable' }))
  }, [])
  useEffect(() => { load() }, [load])

  const state = info?.state || 'loading'
  const ready = state === 'ready'
  // só sugere uma porta que o servidor leu como livre (ou a da rota atual); sem leitura, o usuário escolhe
  const port = ((ready || state === 'needs_serve') && info.https_port) || '<porta-livre>'
  const local = info?.local_port || '<porta-do-Órbita>'
  const label = state === 'loading' ? 'Verificando…' : ready ? `HTTPS ativo em :${info.https_port}` : 'HTTPS não configurado'

  return (
    <Card icon="lock" title="HTTPS no celular (microfone)" testId="ts-https"
      desc="O iPhone só libera o microfone em HTTPS. O Tailscale Serve cria esse endereço, visível apenas na sua rede privada.">
      <div className="ts-state" data-testid="ts-https-state" data-state={state}>
        <Icon name={ready ? 'dot-ok' : 'dot'} /> <b>{label}</b>
      </div>
      {state === 'needs_certs' && <div className="st-row-desc">Antes, ative MagicDNS e certificados HTTPS no painel de administração do Tailscale.</div>}
      {state === 'funnel_blocked' && <div className="st-msg err">A rota deste Órbita está pública (Funnel) e não é usada. Desfaça-a e crie uma rota só com serve.</div>}
      {ready && info.https_url && <div className="st-row-desc">Endereço: <code>{info.https_url}</code></div>}
      <ol style={{ paddingLeft: 18, margin: '8px 0' }}>
        {!ready && <li><b>Crie a rota</b> (no terminal deste computador), numa porta que não esteja em uso: confira antes com <code>tailscale serve status</code>. O Serve aceita 443, 8443 e 10000.
          <Cmd testId="ts-https-apply" text={`tailscale serve --bg --https=${port} http://127.0.0.1:${local}`} /></li>}
        <li><b>Para desfazer</b>, só a porta do Órbita:
          <Cmd testId="ts-https-off" text={`tailscale serve --https=${port} off`} /></li>
        <li><b>Pareie de novo</b> o celular pelo QR em https: o login vale só no endereço em que foi feito.</li>
      </ol>
      <div className="st-msg err" role="note">Nunca use <code>funnel</code> (publica na internet) nem <code>serve reset</code> (apaga todas as rotas). Não mexa em rotas de outros sistemas. O Órbita não executa estes comandos.</div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 10 }}>
        <button className="confirm-btn" onClick={() => invoke('openMobileLink')} data-testid="ts-https-qr"><Icon name="phone" /> Abrir no celular</button>
        <button className="confirm-btn" onClick={load} data-testid="ts-https-refresh"><Icon name="refresh" /> Verificar de novo</button>
      </div>
    </Card>
  )
}
