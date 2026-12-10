import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../api'
import { copyToClipboard } from '../utils/clipboard'
import { Card, Row } from './settings/ui'

const STATUS = { ok: ['Compatível', 'st-badge st-badge--ok'], incompativel: ['Incompatível', 'st-badge st-badge--err'],
  aviso: ['Aviso', 'st-badge'], desconhecido: ['Desconhecido', 'st-badge'] }
const UPD = { em_dia: 'Em dia', desatualizado: 'Atualização disponível', nao_verificado: 'Não verificado', sem_claude: 'Claude Code não encontrado' }
const ORIGIN = { externo: 'Claude Code instalado no computador', 'sdk-embutido': 'Embutido no Órbita', nenhum: 'Nenhum' }

/** Órbita P1.1 — Configurações > Diagnóstico > Motor Claude. */
export default function ClaudeRuntimePanel() {
  const [d, setD] = useState(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState(null)
  const [confirmUpd, setConfirmUpd] = useState(false)

  const load = useCallback(async (path = '/api/claude-runtime', post = false) => {
    setBusy(post ? 'check' : 'load')
    try {
      const r = post ? await api(path, {}, { noRetry: true, timeout: 40000 }) : await apiFetch(path, { timeout: 30000 })
      if (r.ok) setD(await r.json())
      else setMsg({ ok: false, text: 'Não foi possível consultar o motor Claude.' })
    } catch { setMsg({ ok: false, text: 'Sem resposta do Órbita.' }) }
    setBusy('')
  }, [])
  useEffect(() => { load() }, [load])

  async function update() {
    setBusy('update'); setMsg(null)
    try {
      const r = await api('/api/claude-runtime/update', { confirm: true }, { noRetry: true, timeout: 330000 })
      const x = await r.json().catch(() => ({}))
      if (r.ok && x.ok) setMsg({ ok: true, text: x.changed ? `Claude Code atualizado: ${x.before} → ${x.after}. ${x.note}` : `Nada a atualizar (versão ${x.after || x.before}).` })
      else setMsg({ ok: false, text: x.error || (x.output ? 'A atualização falhou: ' + x.output : 'A atualização falhou.') })
    } catch { setMsg({ ok: false, text: 'Sem resposta do Órbita.' }) }
    setBusy(''); setConfirmUpd(false); load()
  }
  async function copyDiag() {
    if (!d) return
    const lines = ['# Motor Claude (Órbita)', `Órbita: ${d.orbita_version}`, `SDK: ${d.sdk_version}`, `SO/arq: ${d.os}/${d.arch}`,
      `Claude Code em uso: ${d.effective.version || '?'} (${d.effective.origin})`, `Externo: ${d.external.version || '-'}  Embutido: ${d.bundled.present ? d.bundled.version : 'não'}`,
      `Atualização: ${UPD[d.update.status]} (última: ${d.update.latest || '-'})`,
      ...d.models.map(m => `${m.model}: ${m.status}${m.required ? ' (exige ' + m.required + ', ' + m.level + ')' : ''}`)]
    setMsg({ ok: await copyToClipboard(lines.join('\n')), text: 'Diagnóstico copiado (sem tokens nem conversas).' })
  }
  if (!d) return <Card icon="stethoscope" title="Motor Claude" desc={busy ? 'Consultando…' : 'Indisponível.'} testId="claude-runtime" />
  const bad = d.incompatible || []
  return (
    <Card icon="stethoscope" title="Motor Claude" testId="claude-runtime"
      desc="Qual Claude Code o Órbita usa de verdade e se ele aceita os modelos oferecidos. Atualizar o Claude Code (externo) é diferente de atualizar o Órbita.">
      {bad.length > 0 && (
        <div className="st-banner st-banner--err" role="alert" data-testid="runtime-incompatible">
          O Claude Code em uso ({d.effective.version}) está desatualizado para: {bad.join(', ')}. Seu histórico está preservado.
          {d.actions.update_claude_code ? ' Use “Atualizar Claude Code”.' : ' Atualize o Órbita.'}
        </div>
      )}
      <Row label="Versão do Órbita">{d.orbita_version}</Row>
      <Row label="Claude Agent SDK">{d.sdk_version || '—'}</Row>
      <Row label="Claude Code usado nas sessões" desc={ORIGIN[d.effective.origin]}>{d.effective.version || 'não encontrado'}</Row>
      <Row label="Claude Code instalado no computador">{d.external.version || '—'}</Row>
      <Row label="Claude Code embutido no Órbita">{d.bundled.present ? d.bundled.version : 'não incluído neste aplicativo'}</Row>
      {d.differs && <p className="st-desc">O externo e o embutido são versões diferentes; as sessões usam o indicado acima.</p>}
      <Row label="Status da atualização" desc={d.update.last_check ? 'Última verificação: ' + new Date(d.update.last_check * 1000).toLocaleString() : 'Nunca verificado'}>
        {UPD[d.update.status]}{d.update.latest ? ` (mais recente: ${d.update.latest})` : ''}
      </Row>
      {d.update.latest_error && <p className="st-desc">Não foi possível consultar a versão mais recente: {d.update.latest_error}</p>}
      <div style={{ margin: '8px 0' }}>
        {d.models.filter(m => m.required).map(m => {
          const [t, c] = STATUS[m.status] || STATUS.desconhecido
          return <div key={m.model} className="st-row-desc" data-testid={'compat-' + m.model}><span className={c}>{t}</span> {m.model} — exige {m.required} ({m.level})</div>
        })}
      </div>
      <p className="st-desc">{d.actions.why}</p>
      <div className="recover-actions">
        <button className="st-btn" disabled={!!busy} onClick={() => load('/api/claude-runtime?fresh=1')}>Verificar compatibilidade</button>
        <button className="st-btn" disabled={!!busy} onClick={() => load('/api/claude-runtime/check', true)}>Verificar atualizações</button>
        {d.actions.update_claude_code && d.local && !confirmUpd && <button className="st-btn st-btn--primary" disabled={!!busy || d.active_sessions > 0} data-testid="runtime-update" onClick={() => setConfirmUpd(true)}>Atualizar Claude Code</button>}
        {confirmUpd && <button className="st-btn st-btn--danger" disabled={busy === 'update'} onClick={update}>{busy === 'update' ? 'Atualizando…' : 'Confirmar: rodar “claude update”'}</button>}
        {d.actions.update_orbita && <span className="st-desc" data-testid="runtime-update-orbita">Para corrigir, atualize o Órbita em Configurações &gt; Atualizações.</span>}
        <button className="st-btn" onClick={copyDiag}>Copiar diagnóstico</button>
      </div>
      {d.active_sessions > 0 && d.actions.update_claude_code && <p className="st-desc">Há {d.active_sessions} sessão(ões) em execução: aguarde terminarem para atualizar.</p>}
      {d.actions.update_claude_code && !d.local && <p className="st-desc" data-testid="runtime-remote">A atualização do Claude Code só pode ser feita no próprio computador onde o Órbita está instalado.</p>}
      {msg && <p role="status" className="st-desc" style={{ color: msg.ok ? 'var(--green)' : 'var(--red)' }}>{msg.text}</p>}
    </Card>
  )
}
