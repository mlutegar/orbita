import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import Icon from '../Icon'

function shortCmd(cmdline) {
  if (!cmdline) return ''
  return cmdline.length > 80 ? cmdline.slice(0, 80) + '…' : cmdline
}

export default function PortsScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const [ports, setPorts] = useState([])
  const [orphans, setOrphans] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [onlyDev, setOnlyDev] = useState(true)
  const [search, setSearch] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const r = await apiFetch('/api/ports')
      const d = await r.json()
      if (d.error) {
        setError(d.error)
        setPorts([])
      } else {
        setPorts(d.ports || [])
      }
    } catch (e) {
      setError('Erro ao consultar: ' + e)
    }
    setLoading(false)

    try {
      const r2 = await apiFetch('/api/ports/orphans')
      const d2 = await r2.json()
      setOrphans(d2.orphans || [])
    } catch (e) {
      // silencioso - é só um extra
    }
  }, [])

  useEffect(() => {
    if (active) load()
  }, [active, load])

  function close() {
    if (activeKey && tabs[activeKey]) {
      dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    } else {
      dispatch({ type: 'SET_SCREEN', screen: 'picker' })
    }
  }

  async function killProcess(p) {
    if (!confirm(`Finalizar o processo "${p.process}" (PID ${p.pid}) que está usando a porta ${p.port}?`)) return
    const r = await api('/api/ports/kill', { pid: p.pid })
    const d = await r.json()
    if (d.error) {
      alert('Erro ao finalizar: ' + d.error)
    } else {
      load()
    }
  }

  async function killAll() {
    const targets = ports.filter(p => !p.is_self)
    if (!targets.length) {
      alert('Nenhum processo para fechar (só o gerenciar_claude está rodando).')
      return
    }
    const lines = targets.map(p => `• :${p.port} — ${p.process} (PID ${p.pid})`).join('\n')
    if (!confirm(`Fechar ${targets.length} processo(s), mantendo apenas o gerenciar_claude?\n\n${lines}`)) return
    const r = await api('/api/ports/kill_many', { pids: targets.map(p => p.pid) })
    const d = await r.json()
    if (!d.ok) {
      alert('Alguns processos não puderam ser finalizados:\n' + JSON.stringify(d.errors, null, 2))
    }
    load()
  }

  async function killOrphans() {
    if (!orphans.length) return
    const lines = orphans.map(o => `• ${o.name} (PID ${o.pid}) — ${shortCmd(o.cmdline)}`).join('\n')
    if (!confirm(`Finalizar ${orphans.length} processo(s) Python/Node sem porta ativa?\n\n${lines}`)) return
    const r = await api('/api/ports/kill_many', { pids: orphans.map(o => o.pid) })
    const d = await r.json()
    if (!d.ok) {
      alert('Alguns processos não puderam ser finalizados:\n' + JSON.stringify(d.errors, null, 2))
    }
    load()
  }

  function openInBrowser(p) {
    const url = `${location.protocol}//${location.hostname}:${p.port}`
    window.open(url, '_blank')
  }

  const term = search.trim().toLowerCase()
  const shown = ports
    .filter(p => !onlyDev || p.is_dev)
    .filter(p => {
      if (!term) return true
      return (
        String(p.port).includes(term) ||
        (p.process || '').toLowerCase().includes(term) ||
        (p.cmdline || '').toLowerCase().includes(term)
      )
    })

  return (
    <div className={'scr' + (active ? ' on' : '')} id="ports">
      <div className="top">
        <button onClick={close}>‹ Voltar</button>
        <div className="title">Portas em uso</div>
        <button onClick={load} style={{ background: 'var(--gray)' }}><Icon name="refresh" /></button>
      </div>
      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: '12px' }}>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <label>
            <input
              type="checkbox"
              checked={onlyDev}
              onChange={e => setOnlyDev(e.target.checked)}
            />
            {' '}Mostrar apenas Python / Node
          </label>
          <input
            className="txt"
            placeholder="filtrar por porta, processo ou comando..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>

        {ports.filter(p => !p.is_self).length > 0 && (
          <button
            className="red"
            onClick={killAll}
            style={{ padding: '12px 16px', fontSize: '14px', fontWeight: '700', borderRadius: '12px' }}
          >
            <Icon name="x" /> Fechar todos os processos (manter gerenciar_claude)
          </button>
        )}

        {orphans.length > 0 && (
          <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px', border: '1px solid #ff9800' }}>
            <div style={{ fontWeight: '700', marginBottom: '6px' }}>
              <Icon name="ghost" /> {orphans.length} processo(s) Python/Node sem porta ativa
            </div>
            <div style={{ fontSize: '13px', color: 'var(--muted)', marginBottom: '10px' }}>
              Provavelmente sobraram de um servidor que foi fechado sem encerrar o processo (`Ctrl+C` incompleto). Costumam ser a causa de &quot;porta já em uso&quot; mesmo sem nada visível rodando.
            </div>
            {orphans.map(o => (
              <div key={o.pid} style={{ fontSize: '13px', color: 'var(--muted)', marginBottom: '4px' }}>
                • {o.name} (PID {o.pid}) — {shortCmd(o.cmdline)}
              </div>
            ))}
            <button
              className="red"
              onClick={killOrphans}
              style={{ marginTop: '10px', padding: '8px 12px', fontSize: '13px' }}
            >
              <Icon name="x" /> Finalizar todos
            </button>
          </div>
        )}

        {loading && (
          <div style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 0' }}>
            <Icon name="working" /> Consultando portas...
          </div>
        )}

        {error && (
          <div style={{ color: '#ff8a80', fontSize: '14px', padding: '8px 0' }}>
            {error}
          </div>
        )}

        {!loading && !error && shown.length === 0 && (
          <div style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 0' }}>
            Nenhuma porta encontrada.
          </div>
        )}

        {shown.map(p => (
          <div
            key={p.proto + ':' + p.addr + ':' + p.port + ':' + p.pid}
            style={{
              background: 'var(--card)', padding: '12px 16px', borderRadius: '12px',
              display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px',
              border: p.conflict_group ? '1px solid #ff9800' : (p.is_self ? '1px solid #2e7d32' : 'none'),
            }}
          >
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: '18px', fontWeight: '700', display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                <Icon name="plug" /> :{p.port}
                {p.is_dev && (
                  <span style={{
                    fontSize: '12px', fontWeight: '600',
                    color: '#8bc34a', border: '1px solid #8bc34a', borderRadius: '6px', padding: '1px 6px',
                  }}>
                    {p.process}
                  </span>
                )}
                {p.is_self && (
                  <span style={{
                    fontSize: '12px', fontWeight: '600',
                    color: '#2e7d32', border: '1px solid #2e7d32', borderRadius: '6px', padding: '1px 6px',
                  }}>
                    <Icon name="arrow-left" /> este servidor
                  </span>
                )}
                {p.conflict_group && (
                  <span style={{
                    fontSize: '12px', fontWeight: '600',
                    color: '#ff9800', border: '1px solid #ff9800', borderRadius: '6px', padding: '1px 6px',
                  }}>
                    <Icon name="warn" /> possível conflito
                  </span>
                )}
              </div>
              <div style={{ fontSize: '13px', color: 'var(--muted)', marginTop: '4px' }}>
                {p.proto.toUpperCase()} · {p.addr || '0.0.0.0'} · {p.process} (PID {p.pid})
              </div>
              {p.cmdline && (
                <div
                  title={p.cmdline}
                  style={{ fontSize: '12px', color: 'var(--muted)', marginTop: '2px', fontFamily: 'monospace', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}
                >
                  {shortCmd(p.cmdline)}
                </div>
              )}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', flexShrink: 0 }}>
              <button
                onClick={() => openInBrowser(p)}
                style={{ background: 'var(--gray)', padding: '8px 12px', fontSize: '13px' }}
              >
                <Icon name="globe" /> Abrir
              </button>
              {!p.is_self && (
                <button
                  className="red"
                  onClick={() => killProcess(p)}
                  style={{ padding: '8px 12px', fontSize: '13px' }}
                >
                  <Icon name="x" /> Finalizar
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
