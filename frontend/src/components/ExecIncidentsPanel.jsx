import React, { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../api'
import { copyToClipboard } from '../utils/clipboard'
import { fmtDur } from '../utils/execHealth'

const OUTCOME = {
  done: 'concluída', failed: 'falhou', cancelled: 'cancelada', unknown: 'resultado desconhecido',
  unknown_after_restart: 'interrompida por reinício (resultado desconhecido)',
}

/** Órbita P1.2.1 — Configurações → Diagnóstico: histórico PERSISTENTE (sobrevive a reinícios) de falhas, cancelamentos sem
 *  resposta, travamentos, encerramentos forçados, recuperações e resultados desconhecidos. Sem conversas nem comandos. */
export default function ExecIncidentsPanel() {
  const [data, setData] = useState(null)
  const [msg, setMsg] = useState('')
  const [open, setOpen] = useState(false)

  const load = useCallback(async () => {
    try {
      const r = await apiFetch('/api/exec/incidents')
      if (r.ok) setData(await r.json())
      else setMsg('Não foi possível carregar o histórico.')
    } catch { setMsg('Sem resposta do Órbita.') }
  }, [])
  useEffect(() => { load() }, [load])

  async function copy() {
    try {
      const d = await (await apiFetch('/api/exec/incidents/diagnostic')).json()
      setMsg((await copyToClipboard(d.text)) ? 'Diagnóstico copiado (sem prompts, conversas, comandos, tokens ou dados de clientes).' : 'Não foi possível copiar.')
    } catch { setMsg('Não foi possível montar o diagnóstico.') }
  }

  const inc = data?.incidents || []
  return (
    <div className="exec-incidents" data-testid="exec-incidents" style={{ marginTop: 14 }}>
      <h3 style={{ margin: '0 0 6px 0' }}>Histórico de execuções e incidentes</h3>
      <p style={{ fontSize: 12, opacity: 0.8, margin: '0 0 6px' }}>
        Guardado neste computador e mantido depois de reiniciar o Órbita (últimos {data?.retention_days || 30} dias, no máximo {data?.max || 200} registros).
        Não guarda conversas, comandos, saídas, tokens nem senhas.
      </p>
      {data && data.force && (
        <p style={{ fontSize: 12, margin: '0 0 6px' }} data-testid="exec-force-capability">
          Encerramento forçado nesta plataforma: <b>{data.force.ok ? 'disponível (verificado agora)' : 'indisponível'}</b>
          {!data.force.ok && data.force.reason ? ` — ${data.force.reason}` : ''}
        </p>
      )}
      {!data && !msg && <p>Carregando…</p>}
      {data && inc.length === 0 && <p data-testid="exec-incidents-empty">Nenhum incidente registrado.</p>}
      {inc.length > 0 && (
        <ul className="exec-incident-list" style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: 6 }}>
          {(open ? inc : inc.slice(0, 8)).map(i => (
            <li key={i.run} data-testid="exec-incident" style={{ border: '1px solid var(--z700)', borderRadius: 8, padding: '6px 10px', fontSize: 13 }}>
              <div><b>{i.labels.join(' · ')}</b></div>
              <div style={{ opacity: 0.85 }}>
                {new Date(i.started * 1000).toLocaleString()} · duração {fmtDur(i.duration_s)} · {i.prov || '?'}{i.model ? ` · ${i.model}` : ''}
                {i.proj ? ` · pasta ${i.proj}` : ''}
              </div>
              <div style={{ opacity: 0.85 }}>
                Resultado: {OUTCOME[i.outcome] || i.outcome}
                {i.last_event ? ` · último evento: ${i.last_event}` : ''}{i.tool ? ` · ferramenta: ${i.tool}` : ''}
              </div>
              {i.reason && <div style={{ opacity: 0.7, fontSize: 12 }}>{i.reason}</div>}
            </li>
          ))}
        </ul>
      )}
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 8 }}>
        {inc.length > 8 && <button className="confirm-btn" onClick={() => setOpen(o => !o)}>{open ? 'Mostrar menos' : `Mostrar todos (${inc.length})`}</button>}
        <button className="confirm-btn" onClick={load}>Atualizar</button>
        <button className="confirm-btn" data-testid="exec-incidents-copy" onClick={copy}>Copiar diagnóstico para suporte</button>
      </div>
      {msg && <p role="status" style={{ fontSize: 12 }}>{msg}</p>}
    </div>
  )
}
