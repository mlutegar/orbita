import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../../api'
import { copyToClipboard } from '../../utils/clipboard'
import { fmtDur, cancelLabel } from '../../utils/execHealth'
import { diagnoseConnection, VERDICT_TEXT } from '../../utils/connState'

const KIND_TEXT = {
  version_incompatible: 'O Claude Code usado pelo Órbita está desatualizado para o modelo desta aba.',
}
const STATUS_TEXT = {
  idle: 'ociosa', active: 'em execução normal', long_running: 'execução longa (há processo trabalhando)',
  possibly_stuck: 'possivelmente travada', process_dead: 'processo encerrado (a execução nunca vai concluir)',
  unknown: 'estado desconhecido',
}

/** Órbita P1.1/P1.2 — "Recuperar sessão": estado real, ações seguras, nada é repetido sozinho, histórico intacto. */
export default function RecoverSessionModal({ sessionKey, onClose }) {
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')
  const [draft, setDraft] = useState(null)
  const [confirm, setConfirm] = useState('')       // 'cancel' | 'force' | 'recover_state'

  const [light, setLight] = useState(null)       // P10.1.26: diagnóstico LEVE do envio (só memória): não depende do que travou
  const loadLight = useCallback(async () => {
    try {
      const r = await apiFetch('/api/send/state?key=' + encodeURIComponent(sessionKey))
      setLight(await r.json())
      return true
    } catch { setLight({ unreachable: true, verdict: await diagnoseConnection() }); return false }
  }, [sessionKey])
  const inspect = useCallback(async () => {
    setMsg('')
    const light1 = loadLight()
    try {
      const r = await api('/api/session/recover', { key: sessionKey }, { noRetry: true, timeout: 20000 })
      setData(await r.json())
      if (!(await light1)) loadLight()      // o servidor voltou: não deixa o aviso de "sem resposta" velho na tela
    } catch { setMsg('A verificação completa não respondeu — veja abaixo o estado do envio, que não depende dela.') }
  }, [sessionKey, loadLight])
  useEffect(() => { inspect() }, [inspect])

  async function act(action, extra) {
    setBusy(action); setMsg('')
    try {
      const r = await api('/api/session/recover', { key: sessionKey, action, ...extra }, { noRetry: true, timeout: 30000 })
      const d = await r.json().catch(() => ({}))
      if (!r.ok && r.status !== 207) setMsg((d.error || 'Não foi possível concluir.') + (d.next_step ? ' ' + d.next_step : ''))
      else if (action === 'draft') setDraft(d)
      else if (action === 'force') setMsg(d.ok ? 'Execução encerrada à força (só esta aba). O histórico foi preservado.'
        : 'Alguns processos não encerraram: ' + (d.survivors || []).join(', ') + '. A sessão não foi liberada.')
      else if (action === 'cancel') setMsg('Cancelamento solicitado. Acompanhe o estado; se o agente não responder, o encerramento forçado ficará disponível.')
      else if (action === 'recover_state') setMsg('Estado recuperado. O resultado da última execução é desconhecido: confira o projeto. Nada foi reenviado.')
      else setMsg(action === 'reconnect' ? 'Sessão retomada. Nenhuma mensagem foi reenviada.' : 'Estado verificado novamente.')
      if (action !== 'draft') inspect()
    } catch { setMsg('Sem resposta do Órbita.') }
    setBusy(''); setConfirm('')
  }
  async function killOrphan(o) {
    if (!window.confirm(`Encerrar ${o.name || 'o processo'} (PID ${o.pid})? Só ele será encerrado; isto não desfaz alterações já feitas.`)) return
    setBusy('orphan'); setMsg('')
    try {
      const r = await api('/api/exec/kill_orphan', { key: sessionKey, pid: o.pid, confirm: true }, { noRetry: true, timeout: 20000 })
      const d = await r.json().catch(() => ({}))
      setMsg(r.ok && d.ok ? `Processo ${o.pid} encerrado e verificado.` : (d.error || 'Não foi possível encerrar com segurança. Nada foi encerrado.'))
    } catch { setMsg('Sem resposta do Órbita.') }
    setBusy(''); inspect()
  }
  async function copyDiag() {
    try {
      const r = await apiFetch('/api/session/diagnostic?key=' + encodeURIComponent(sessionKey))
      const d = await r.json()
      setMsg((await copyToClipboard(d.text)) ? 'Diagnóstico copiado (sem conversas, tokens ou dados de clientes).' : 'Não foi possível copiar.')
    } catch { setMsg('Não foi possível montar o diagnóstico.') }
  }
  const opt = id => (data?.options || []).find(o => o.id === id)
  const h = data?.health
  const owned = (h?.force?.owned || []).map(o => `${o.name || 'processo'} (PID ${o.pid})`).join(', ')
  const kept = (h?.force?.preserved || [])
  const orphans = (h?.force?.owned || []).filter(o => !String(o.proof).startsWith('processo do Claude'))
  return (
    <div className="modal-overlay confirm-overlay" role="dialog" aria-modal="true" data-testid="recover-modal" onClick={onClose}>
      <div className="confirm-box recover-box" style={{ maxWidth: 560, maxHeight: '85vh', overflow: 'auto' }} onClick={e => e.stopPropagation()}>
        <h3>Recuperar sessão</h3>
        {!data && !msg && <p>Consultando o estado real da execução…</p>}
        {light && !light.unreachable && (
          <ul className="recover-facts" data-testid="recover-send-state">
            <li>Envio: trava da aba <b>{light.lock_held ? 'em uso' : 'livre'}</b>{light.stage ? <> · etapa <b>{light.stage.label}</b> há {light.stage.since_s} s (limite {light.stage_timeout_s} s)</> : ''}</li>
            <li>Fila da aba: <b>{light.queue_len}</b>{light.queue_held ? ` (retida: ${light.queue_held.reason || 'aguardando sua decisão'})` : ''}</li>
            {(light.runs || []).filter(r => ['received', 'queued', 'running'].includes(r.state)).map(r => (
              <li key={r.msg_id}>Mensagem {r.state === 'running' ? 'em execução' : r.state === 'queued' ? 'na fila' : 'recebida'} há {r.age_s} s{r.wait ? ` — ${r.wait}` : ''}
                {r.cancellable && <> <button className="st-btn st-btn--sm" data-testid="recover-cancel-pending" onClick={async () => {
                  try {
                    const rr = await api('/api/runs/cancel', { key: sessionKey, msg_id: r.msg_id }, { noRetry: true, timeout: 15000 })
                    const j = await rr.json().catch(() => ({}))
                    setMsg(rr.ok && j.ok ? 'Envio cancelado antes de iniciar. O texto foi preservado: ' + (j.text || '').slice(0, 200) : (j.error || 'Não foi possível cancelar.'))
                  } catch { setMsg('Sem resposta do Órbita.') }
                  loadLight()
                }}>Cancelar este envio</button></>}
              </li>
            ))}
          </ul>
        )}
        {light?.unreachable && <p className="recover-warn" data-testid="recover-unreachable" data-verdict={light.verdict}>O diagnóstico leve não teve resposta. {VERDICT_TEXT[light.verdict]} O estado da execução é desconhecido por enquanto: nada foi reenviado nem cancelado.</p>}
        {(light?.unreachable || (!data && msg)) && <button className="st-btn" data-testid="recover-retry" onClick={inspect}>Consultar de novo</button>}
        {data && (
          <>
            <ul className="recover-facts">
              <li>Execução: <b>{data.busy ? 'ocupada' : 'livre'}</b>{h ? ' — ' + (STATUS_TEXT[h.status] || h.status) : ''}</li>
              {h?.reason && <li>Motivo: {h.reason}</li>}
              {h?.busy && <li>Em execução há <b>{fmtDur(h.duration_s)}</b> · última atividade há <b>{fmtDur(h.idle_s)}</b>{h.last_event ? ` (${h.last_event})` : ''}</li>}
              <li>Processo do Claude: <b>{data.process_alive === true ? 'ativo' : data.process_alive === false ? 'encerrado' : 'não iniciado/desconhecido'}</b>
                {h?.process?.children_alive ? ` · ${h.process.children_alive} processo(s) filho(s)` : ''}{h?.process?.orphans ? ` · ${h.process.orphans} órfão(s)` : ''}</li>
              {h?.cancel && <li>Cancelamento: <b>{cancelLabel(h.cancel.state)}</b> · há {fmtDur(h.cancel.since_s)}{h.cancel.attempts > 1 ? ` · ${h.cancel.attempts} cliques` : ''}</li>}
              <li>Tarefas em segundo plano: <b>{h ? h.bg_running : 0}</b> rodando{h?.bg_orphans ? ` · ${h.bg_orphans} órfã(s)` : ''}</li>
              <li>Mensagens pendentes: <b>{(data.pending || []).length}</b> · fila: <b>{h?.queue?.pending || 0}</b>{h?.queue?.held ? ' (retida: não roda sozinha)' : ''}</li>
              <li>Histórico: <b>preservado</b></li>
            </ul>
            {data.incompatible && <p className="recover-warn">{KIND_TEXT[data.incompatible.kind] || data.incompatible.message} {data.incompatible.next_step}</p>}
            {data.warning && <p className="recover-warn">{data.warning}</p>}
            <p className="recover-note">Interromper uma execução <b>não desfaz</b> alterações que ela já fez nos arquivos.</p>
            <div className="recover-actions">
              <button className="st-btn" disabled={!!busy} data-testid="recover-recheck" onClick={() => act('recheck')}>Verificar novamente</button>
              {opt('reconnect') && <button className="st-btn st-btn--primary" disabled={!!busy || !!data.incompatible} data-testid="recover-reconnect" onClick={() => act('reconnect')}>Retomar a conversa</button>}
              {opt('cancel') && confirm !== 'cancel' && <button className="st-btn" disabled={!!busy} data-testid="recover-cancel" onClick={() => setConfirm('cancel')}>Solicitar cancelamento…</button>}
              {confirm === 'cancel' && <button className="st-btn st-btn--danger" disabled={!!busy} data-testid="recover-cancel-confirm" onClick={() => act('cancel', { confirm: true })}>Confirmar cancelamento (só esta aba)</button>}
              {opt('recover_state') && confirm !== 'recover_state' && <button className="st-btn" disabled={!!busy} data-testid="recover-state" onClick={() => setConfirm('recover_state')}>Recuperar estado da sessão…</button>}
              {confirm === 'recover_state' && <button className="st-btn st-btn--danger" disabled={!!busy} data-testid="recover-state-confirm" onClick={() => act('recover_state', { confirm: true })}>Confirmar: liberar a aba (resultado desconhecido)</button>}
              {opt('force') && confirm !== 'force' && <button className={'st-btn ' + (opt('force').recommended ? 'st-btn--danger' : '')} disabled={!!busy} data-testid="recover-force" onClick={() => setConfirm('force')}>Forçar encerramento desta execução…</button>}
              {confirm === 'force' && (
                <div className="recover-force" data-testid="recover-force-box">
                  <p>Serão encerrados <b>somente</b> os processos comprovadamente desta execução: {owned || 'nenhum encontrado'}.
                    {(h?.force?.unproven || []).length > 0 && ` Não serão tocados (posse não comprovada): ${h.force.unproven.map(u => 'PID ' + u.pid).join(', ')}.`}
                    {kept.length > 0 && ` Preservados (serviços em escuta): ${kept.map(k => `${k.name || 'processo'} (PID ${k.pid})`).join(', ')}.`}
                    {' '}Outras abas, servidores e bancos de dados ficam intactos.</p>
                  <button className="st-btn st-btn--danger" disabled={!!busy} data-testid="recover-force-confirm" onClick={() => act('force', { confirm: true })}>Forçar encerramento</button>
                  <button className="st-btn" onClick={() => setConfirm('')}>Voltar</button>
                </div>
              )}
              {h && !h.force?.supported && h.provider === 'claude' && <p className="recover-note" data-testid="recover-force-off">Encerramento forçado indisponível neste computador: {h.force.reason}</p>}
              {orphans.length > 0 && h.force?.supported && (
                <div className="recover-orphans" data-testid="recover-orphans">
                  <p className="recover-note">Processos órfãos desta execução (posse comprovada). Encerrar um deles não mexe no resto:</p>
                  {orphans.map(o => <button key={o.pid} className="st-btn" disabled={!!busy} data-testid="recover-kill-orphan" onClick={() => killOrphan(o)}>Encerrar {o.name || 'processo'} (PID {o.pid})</button>)}
                </div>
              )}
              {opt('draft') && <button className="st-btn" disabled={!!busy} onClick={() => act('draft')}>Criar sessão de recuperação (contexto revisado)</button>}
              <button className="st-btn" data-testid="recover-diag" onClick={copyDiag}>Copiar diagnóstico</button>
            </div>
          </>
        )}
        {draft && (
          <div>
            <p style={{ fontSize: 12 }}>{draft.note} ({draft.included_turns} de {draft.total_turns} trocas.) Revise antes de colar numa nova aba.</p>
            <textarea className="txt" readOnly style={{ width: '100%', height: 140, fontSize: 12 }} value={draft.draft} />
            <button className="st-btn" onClick={async () => setMsg((await copyToClipboard(draft.draft)) ? 'Rascunho copiado.' : 'Não foi possível copiar.')}>Copiar rascunho</button>
          </div>
        )}
        {msg && <p role="status" data-testid="recover-msg">{msg}</p>}
        <div style={{ textAlign: 'right', marginTop: 10 }}><button className="st-btn" onClick={onClose}>Fechar</button></div>
      </div>
    </div>
  )
}
