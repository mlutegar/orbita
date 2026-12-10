import React, { useState } from 'react'
import useRemoteUpdate from '../hooks/useRemoteUpdate'
import Icon from './Icon'
import { STEPS, ACTIVE, viewState, describeAccess, blockedReason, activityText, isStaleFrontend, refreshPwa, LABEL } from '../utils/remoteUpdate'

function when(ts) {
  if (!ts) return 'nunca'
  try { return new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '—' }
}

const muted = { fontSize: 12, color: 'var(--muted)' }

function Steps({ vs, op }) {
  // a etapa de espera só aparece quando o usuário pediu "quando as execuções terminarem" (senão nunca houve espera)
  const steps = STEPS.filter(([k]) => k !== 'waiting_runs' || (op && op.mode === 'when_idle') || vs.state === 'waiting_runs')
  const cur = steps.findIndex(([k]) => k === vs.state)
  const failed = vs.state === 'failed'
  return (
    <ol className="ru-steps" aria-label="Etapas da atualização" style={{ listStyle: 'none', padding: 0, margin: '10px 0 0' }}>
      {steps.map(([k, label], i) => {
        const done = !failed && cur > i
        const now = !failed && cur === i
        return (
          <li key={k} data-step={k} data-status={done ? 'done' : now ? 'now' : 'todo'}
              style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, padding: '3px 0',
                opacity: done || now ? 1 : 0.45, fontWeight: now ? 700 : 400,
                color: now ? 'var(--t-blue)' : done ? 'var(--t-green)' : 'inherit' }}>
            <span aria-hidden="true" style={{ width: 16 }}>{done ? '✓' : now ? '●' : '○'}</span>
            {label}
            {now && vs.progress != null && <b style={{ marginLeft: 'auto' }}>{Math.round(vs.progress * 100)}%</b>}
          </li>
        )
      })}
    </ol>
  )
}

function ConfirmModal({ v, mode, busy, error, onCancel, onConfirm }) {
  const [pw, setPw] = useState('')
  const av = v.available
  return (
    <div role="dialog" aria-modal="true" aria-label="Confirmar atualização" className="ru-confirm"
         style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.55)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9500, padding: 16 }}>
      <div className="st-card" style={{ maxWidth: 420, width: '100%', margin: 0 }}>
        <h3 className="st-card-title"><Icon name="lock" size="lg" /> Confirmar atualização</h3>
        <p style={{ fontSize: 14, margin: '4px 0 10px' }}>
          Atualizar o Órbita do computador <b>{v.instance.host || '—'}</b> de <b>{v.version}</b> para <b>{av.version}</b>
          {mode === 'when_idle' ? ', quando todas as execuções terminarem' : ', agora'}?
        </p>
        <p style={muted}>O Órbita vai fechar e reabrir sozinho. Suas sessões, projetos e histórico são preservados. Nenhum prompt é reexecutado.</p>
        <label className="st-row" style={{ display: 'block', marginTop: 10 }}>
          Digite sua senha de administrador para confirmar
          <input className="txt" type="password" autoComplete="current-password" value={pw} autoFocus
                 onChange={e => setPw(e.target.value)} style={{ width: '100%', boxSizing: 'border-box', marginTop: 4 }} />
        </label>
        {error && <div role="alert" style={{ color: 'var(--t-red)', fontSize: 13, marginTop: 8 }}>{error}</div>}
        <div className="st-actions">
          <button className="st-btn" onClick={onCancel} disabled={busy}>Cancelar</button>
          <button className="st-btn st-btn--primary" disabled={busy || !pw} onClick={() => onConfirm(pw)}>
            {busy ? 'Confirmando…' : `Atualizar para ${av.version}`}
          </button>
        </div>
      </div>
    </div>
  )
}

/** Configurações → Atualizações vista de um celular/navegador remoto (e de um servidor): usa o atualizador existente. */
export default function RemoteUpdatePanel({ fallbackVersion = '' }) {
  const { v, offline, since, busy, error, check, cancel, ack, install, builtVersion } = useRemoteUpdate()
  const [confirm, setConfirm] = useState(null)
  if (!v) {
    return (
      <div id="settings-updates" className="st-card">
        <h3 className="st-card-title"><Icon name="refresh" size="lg" /> Atualizações</h3>
        <div style={{ fontSize: 13 }}>{fallbackVersion ? <>Versão <b>{fallbackVersion}</b></> : 'Consultando o Órbita…'}</div>
        {error && <div style={{ ...muted, color: 'var(--t-red)' }}>{error}</div>}
      </div>
    )
  }
  const op = v.op
  const vs = viewState(op, { offline, since, runningVersion: v.version })
  const working = ACTIVE.includes(vs.state) || vs.state === 'reconnecting'
  const block = blockedReason(v)
  const wait = activityText(v.activity)
  const av = v.available
  const stale = isStaleFrontend(builtVersion, v.version) && !working && vs.state !== 'done'   // durante/depois da atualização a troca é automática
  const cr = v.check_result
  const standalone = typeof window !== 'undefined' && (window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true)
  const can = !block && !working

  return (
    <div id="settings-updates" className="st-card" data-ru-state={vs.state}>
      <h3 className="st-card-title"><Icon name="refresh" size="lg" /> Atualizações</h3>

      {/* instância acessada */}
      <div className="ru-instance" style={{ fontSize: 13, lineHeight: 1.55 }}>
        <div>Computador: <b>{v.instance.host || '—'}</b> <span style={muted}>({v.instance.kind === 'server' ? 'servidor/VPS' : v.instance.kind === 'desktop' ? `${v.instance.platform} ${v.instance.arch}` : 'código-fonte'})</span></div>
        <div>Versão instalada (servidor): <b>{v.version}</b> · canal {v.instance.channel === 'rc' ? 'Teste (rc)' : 'Estável'}</div>
        <div style={muted}>Interface carregada: {builtVersion} · Acesso: {typeof location !== 'undefined' ? `${describeAccess(location.hostname, standalone)} (${location.host})` : ''}</div>
        <div style={muted}>Última busca: {when(v.last_check)}</div>
        <div data-ru-device={v.device_authorized ? 'authorized' : 'not-authorized'}>Atualização remota: <b>{!v.enabled ? 'desativada' : v.device_authorized ? 'este dispositivo está autorizado' : 'este dispositivo não está autorizado'}</b></div>
        {wait && <div data-ru-activity>Execuções ativas: <b>{wait}</b></div>}
      </div>
      {stale && (
        <div role="status" className="st-msg" style={{ color: 'var(--t-yellow, #b7791f)', fontWeight: 600 }}>
          Esta tela é da versão {builtVersion}, mas o Órbita acessado está na {v.version}. Os arquivos da interface estão em cache.
          <div><button className="st-btn st-btn--sm" onClick={refreshPwa}>Recarregar interface</button></div>
        </div>
      )}

      {/* bloqueios: VPS/Docker, código-fonte, remoto desativado, sem conta */}
      {block && (
        <div role="status" data-ru-blocked={!v.supported ? 'unsupported' : !v.enabled ? 'disabled' : 'account'} className="st-msg"
             style={{ marginTop: 10, fontSize: 13, color: 'var(--t-yellow, #b7791f)' }}>
          <Icon name="warn" /> {block}
          {v.supported && !v.enabled && (
            <div style={muted}>Para liberar: abra o Órbita <b>no computador</b> → Configurações → Atualizações → “Permitir atualização remota do Órbita por dispositivos autorizados”. É feito uma única vez e pode ser revogado.</div>
          )}
        </div>
      )}

      <div className="st-actions" style={{ marginTop: 10 }}>
        <button className="st-btn" disabled={busy || working || !!block} onClick={check}>{busy && !working ? 'Buscando…' : 'Buscar atualizações'}</button>
      </div>
      {cr && !working && !block && (
        <div role="status" className="st-msg" style={{ fontWeight: 600, color: cr.kind === 'error' ? 'var(--t-red)' : cr.kind === 'available' ? 'var(--t-blue)' : 'var(--t-green)' }}>
          {cr.message}
        </div>
      )}

      {/* atualização disponível + changelog */}
      {av && !working && vs.state !== 'done' && (
        <div className="ru-available" style={{ marginTop: 10, fontSize: 13 }}>
          <b>Versão {av.version}</b>{av.channel === 'rc' ? ' (teste)' : ''} disponível · {(av.size / 1048576).toFixed(0)} MB
          {av.notes && <div className="ru-notes" style={{ whiteSpace: 'pre-wrap', ...muted, marginTop: 4, maxHeight: 180, overflow: 'auto' }}>{av.notes}</div>}
          {can && wait && (
            <div role="status" className="ru-busy" style={{ marginTop: 8, color: 'var(--t-yellow, #b7791f)' }}>
              Há atividade neste computador: {wait}. Atualizar agora está bloqueado; nenhuma sessão será encerrada.
            </div>
          )}
          {can && (
            <div className="st-actions">
              <button className="st-btn st-btn--primary" disabled={busy || !!wait} onClick={() => setConfirm('now')}>Atualizar agora</button>
              <button className="st-btn" disabled={busy} onClick={() => setConfirm('when_idle')}>Atualizar quando as execuções terminarem</button>
            </div>
          )}
        </div>
      )}

      {/* progresso real */}
      {(working || vs.state === 'done' || vs.state === 'failed') && (
        <div className="ru-progress" role="status" aria-live="polite" style={{ marginTop: 12 }}>
          <div style={{ fontWeight: 700, fontSize: 14, color: vs.state === 'done' ? 'var(--t-green)' : vs.state === 'failed' ? 'var(--t-red)' : 'inherit' }}>
            {vs.label}{op && op.version && vs.state !== 'idle' ? ` — ${op.from_version || v.version} → ${op.version}` : ''}
          </div>
          {vs.state === 'reconnecting' && (
            <div style={muted}>A desconexão é esperada: o Órbita fechou para instalar e reabre sozinho. Tentando reconectar automaticamente — não é preciso fechar o navegador.</div>
          )}
          {vs.state === 'waiting_runs' && (
            <div style={muted}>A solicitação está registrada no computador e continua mesmo se você fechar o navegador. {wait ? `Aguardando: ${wait}.` : ''}</div>
          )}
          {vs.progress != null && (
            <div style={{ height: 6, borderRadius: 3, background: 'var(--border, var(--z700))', marginTop: 6, overflow: 'hidden' }}>
              <div style={{ width: `${Math.round(vs.progress * 100)}%`, height: '100%', background: '#3b82f6' }} />
            </div>
          )}
          {(working || vs.state === 'done') && <Steps vs={vs} op={op} />}
          {vs.state === 'done' && <div style={{ color: 'var(--t-green)', fontSize: 13, marginTop: 8 }}>{op.message || `Órbita atualizado para ${v.version}.`} Versão confirmada pelo servidor.</div>}
          {vs.state === 'failed' && (
            <div role="alert" style={{ color: 'var(--t-red)', fontSize: 13, marginTop: 8 }}>
              {vs.gaveUp ? 'O Órbita não voltou a responder. Verifique o computador (o app pode estar fechado) e veja o procedimento de recuperação.' : (op && (op.message || op.error)) || LABEL.failed}
              {op && op.error && !vs.gaveUp && <div style={muted}>Motivo: {op.error}</div>}
            </div>
          )}
          <div className="st-actions">
            {vs.state === 'waiting_runs' && <button className="st-btn" disabled={busy} onClick={cancel}>Cancelar atualização agendada</button>}
            {(vs.state === 'done' || vs.state === 'failed') && !offline && <button className="st-btn" disabled={busy} onClick={ack}>OK</button>}
          </div>
        </div>
      )}
      {Array.isArray(v.history) && v.history.length > 0 && (
        <details className="ru-history" style={{ marginTop: 10, fontSize: 13 }}>
          <summary>Histórico de atualizações</summary>
          <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
            {v.history.map((h, i) => (
              <li key={i} data-history-state={h.state}>{h.from_version ? `${h.from_version} → ` : ''}<b>{h.version}</b> · {h.state === 'done' ? 'concluída' : h.state === 'failed' ? 'falhou' : h.state}{h.error ? ` — ${h.error}` : ''} <span style={muted}>({when(h.finished_at || h.at)})</span></li>
            ))}
          </ul>
        </details>
      )}
      {error && !confirm && <div role="alert" style={{ color: 'var(--t-red)', fontSize: 13, marginTop: 8 }}>{error}</div>}

      {confirm && av && (
        <ConfirmModal v={v} mode={confirm} busy={busy} error={error} onCancel={() => setConfirm(null)}
                      onConfirm={async pw => { const r = await install({ mode: confirm, password: pw }); if (r.ok) setConfirm(null) }} />
      )}
    </div>
  )
}


/** No PRÓPRIO computador: habilita/revoga a atualização remota (uma vez; a revogação vale na hora). */
export function RemotePermission() {
  const { v, busy, error, setPermission, devices, loadDevices, authorizeDevice, revokeDevice, revokeAllDevices } = useRemoteUpdate()
  const [ask, setAsk] = useState(false)
  const showDevices = !!(v && v.supported && v.enabled && v.local)
  React.useEffect(() => { if (showDevices) loadDevices() }, [showDevices, loadDevices])
  if (!v || !v.supported) return null
  const on = !!v.enabled
  return (
    <div id="settings-remote-update" className="st-card" data-ru-permission={on ? 'on' : 'off'}>
      <h3 className="st-card-title"><Icon name="lock" size="lg" /> Atualização remota</h3>
      <label className="st-row" style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
        <input type="checkbox" checked={on} disabled={busy} onChange={e => (e.target.checked ? setAsk(true) : setPermission(false))} />
        <span>Permitir atualização remota do Órbita por dispositivos autorizados.</span>
      </label>
      <p className="st-desc" style={{ marginBottom: 0 }}>
        {on
          ? 'Ativada. Um celular com a conta de administrador pode buscar e instalar atualizações oficiais deste Órbita, confirmando com a senha. Desmarque para revogar na hora.'
          : 'Desativada. Nenhum dispositivo remoto instala atualizações. Habilite aqui, uma única vez, para atualizar pelo celular.'}
        {' '}Só atualiza o próprio Órbita (manifesto assinado): não controla o Claude Code, o Tailscale, o firewall nem executa comandos.
      </p>
      {showDevices && (
        <div className="ru-devices" data-ru-devices style={{ marginTop: 12 }}>
          <div style={{ fontWeight: 700, fontSize: 14 }}>Dispositivos autorizados</div>
          <p style={muted}>Escolha quais celulares pareados podem atualizar o Órbita. Cada um é autorizado e revogado individualmente.</p>
          {(devices || []).length === 0 && <div style={muted}>Nenhum dispositivo pareado. Pareie o celular em Dispositivos.</div>}
          <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {(devices || []).map(d => (
              <li key={d.ref} data-device={d.ref} data-authorized={d.authorized ? 'yes' : 'no'}
                  style={{ display: 'flex', gap: 8, alignItems: 'center', padding: '6px 0', borderTop: '1px solid var(--border, transparent)', flexWrap: 'wrap' }}>
                <div style={{ flex: 1, minWidth: 160 }}>
                  <b>{d.name}</b>
                  <div style={muted}>{d.authorized ? `Autorizado · último uso: ${d.last_used ? when(d.last_used) : 'nunca'}` : 'Não autorizado'}</div>
                </div>
                {d.authorized
                  ? <button className="st-btn st-btn--sm" disabled={busy} onClick={() => revokeDevice(d.ref)}>Revogar</button>
                  : <button className="st-btn st-btn--sm st-btn--primary" disabled={busy} onClick={() => authorizeDevice(d.ref)}>Autorizar</button>}
              </li>
            ))}
          </ul>
          {(devices || []).some(d => d.authorized) && (
            <div className="st-actions"><button className="st-btn" disabled={busy} onClick={revokeAllDevices}>Revogar todos</button></div>
          )}
        </div>
      )}
      {error && <div role="alert" style={{ color: 'var(--t-red)', fontSize: 13, marginTop: 8 }}>{error}</div>}
      {ask && (
        <div role="dialog" aria-modal="true" aria-label="Habilitar atualização remota" style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.55)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 9500, padding: 16 }}>
          <div className="st-card" style={{ maxWidth: 420, width: '100%', margin: 0 }}>
            <h3 className="st-card-title">Permitir atualização remota?</h3>
            <p style={{ fontSize: 14 }}>Dispositivos com a conta de administrador poderão instalar versões oficiais do Órbita neste computador ({v.instance.host}), com confirmação de senha a cada instalação. Você pode revogar a qualquer momento.</p>
            <div className="st-actions">
              <button className="st-btn" onClick={() => setAsk(false)}>Cancelar</button>
              <button className="st-btn st-btn--primary" disabled={busy} onClick={async () => { const r = await setPermission(true); if (r.ok) setAsk(false) }}>Permitir</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
