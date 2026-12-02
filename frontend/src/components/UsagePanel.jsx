import React, { useState, useRef } from 'react'
import { useApp } from '../context/AppContext'
import { useUiActions } from '../context/UiActionsContext'
import { T } from '../api'
import Icon from './Icon'

function fmt(v) { return '$' + Number(v || 0).toFixed(4) }

function parseResetMs(resetStr) {
  try {
    const clean = resetStr.replace(/\(.*?\)/, '').trim()
    const now = new Date()
    const d = new Date(clean + ' ' + now.getFullYear())
    if (isNaN(d)) return null
    if (d < now) d.setDate(d.getDate() + 7)
    return d - now
  } catch (e) { return null }
}

function fmtDuration(ms) {
  if (ms == null || ms < 0) return null
  const totalMin = Math.round(ms / 60000)
  if (totalMin < 60) return totalMin + ' min'
  const h = Math.floor(totalMin / 60), m = totalMin % 60
  return m > 0 ? `${h}h ${m}min` : `${h}h`
}

function buildProjectionLine(item, prevSnapshot) {
  if (!prevSnapshot) return ''
  const deltaPct = item.pct - prevSnapshot.pct
  const deltaMs = Date.now() - prevSnapshot.ts
  const resetMs = parseResetMs(item.resets)

  let projLine = ''
  if (deltaPct > 0 && deltaMs > 5000) {
    const msTo100 = (100 - item.pct) / deltaPct * deltaMs
    const etaStr = fmtDuration(msTo100)
    if (etaStr) projLine = `No ritmo atual: esgota em ~${etaStr}`
  }

  const resetLine = resetMs != null ? `Reseta em ${fmtDuration(resetMs)}` : ''

  let alertLine = ''
  if (projLine && resetMs != null) {
    const deltaPct2 = item.pct - prevSnapshot.pct
    const deltaMs2 = Date.now() - prevSnapshot.ts
    if (deltaPct2 > 0) {
      const msTo100real = (100 - item.pct) / deltaPct2 * deltaMs2
      if (msTo100real < resetMs) {
        alertLine = `Vai esgotar antes do reset!`
      }
    }
  }

  const lines = [projLine, resetLine, alertLine].filter(Boolean)
  if (!lines.length) return ''
  return lines.join(' · ')
}

export default function UsagePanel() {
  const { state, dispatch } = useApp()
  const { register } = useUiActions()
  const { showUsage, usageData } = state

  const [planLoading, setPlanLoading] = useState(false)
  const [planBars, setPlanBars] = useState(null)
  const [planError, setPlanError] = useState(null)
  const [showRefresh, setShowRefresh] = useState(false)
  const planFirstLoad = useRef(null)

  async function loadPlanUsage() {
    setPlanLoading(true)
    setPlanBars(null)
    setPlanError(null)
    setShowRefresh(false)
    try {
      const r = await fetch('/api/usage_plan?t=' + encodeURIComponent(T))
      const d = await r.json()
      setPlanLoading(false)
      if (!d.ok || !d.items || !d.items.length) {
        setPlanError(d.error || 'Não foi possível obter os limites.')
      } else {
        if (!planFirstLoad.current) {
          planFirstLoad.current = { ts: Date.now(), byLabel: {} }
          d.items.forEach(it => { planFirstLoad.current.byLabel[it.label] = it.pct })
        }
        setPlanBars(d.items)
      }
    } catch (e) {
      setPlanLoading(false)
      setPlanError('Erro ao consultar: ' + e)
    }
    setShowRefresh(true)
  }

  function openUsage() {
    planFirstLoad.current = null
    setPlanBars(null)
    setPlanError(null)
    setShowRefresh(false)
    dispatch({ type: 'SHOW_USAGE' })
    loadPlanUsage()
  }

  function closeUsage() {
    dispatch({ type: 'HIDE_USAGE' })
  }

  // Registra a ação para o menu / PickerScreen dispararem via useUiActions.
  React.useEffect(() => register('openUsage', openUsage), [register])

  const bp = usageData.by_project || {}
  const bpKeys = Object.keys(bp).sort((a, b) => bp[b] - bp[a])
  const bd = usageData.by_day || {}
  const bdKeys = Object.keys(bd).sort().reverse().slice(0, 7)

  return (
    <div
      id="usagepanel"
      className={showUsage ? 'on' : ''}
      onClick={e => { if (e.target === e.currentTarget) closeUsage() }}
    >
      <div id="usagebox">
        <h2>
          <Icon name="chart" /> Uso do plano
          <button onClick={closeUsage}><Icon name="x" /> Fechar</button>
        </h2>

        {planLoading && (
          <div id="u_plan_loading" style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 0' }}>
            <Icon name="working" /> Consultando limites...
          </div>
        )}

        {planBars && (
          <div id="u_plan_bars">
            {planBars.map((item, i) => {
              const p = item.pct
              const tier = p >= 80 ? 'hi' : p >= 50 ? 'mid' : 'ok'
              const snap = planFirstLoad.current
                ? { pct: planFirstLoad.current.byLabel[item.label] ?? p, ts: planFirstLoad.current.ts }
                : null
              const projText = buildProjectionLine(item, snap)
              return (
                <div key={i} className="planbar-wrap">
                  <div className="planbar-label">
                    <span>{item.label}</span>
                    <span className={'pct ' + tier}>{p}% usado</span>
                  </div>
                  <div className="planbar-track">
                    <div className={'planbar-fill ' + tier} style={{ width: p + '%' }}></div>
                  </div>
                  <div className="planbar-reset"><Icon name="refresh" /> reseta {item.resets}</div>
                  {projText && <div className="planbar-proj">{projText}</div>}
                </div>
              )
            })}
          </div>
        )}

        {planError && (
          <div id="u_plan_error" style={{ color: '#ff8a80', fontSize: '14px', padding: '8px 0' }}>
            {planError}
          </div>
        )}

        {showRefresh && (
          <button
            onClick={loadPlanUsage}
            style={{ background: 'var(--gray)', padding: '8px 16px', fontSize: '14px', marginBottom: '4px' }}
          >
            <Icon name="refresh" /> Atualizar
          </button>
        )}

        <div style={{ marginTop: '18px', fontWeight: '700', color: 'var(--muted)', fontSize: '13px', textTransform: 'uppercase', letterSpacing: '.05em' }}>
          Custo estimado (SDK)
        </div>
        <div className="urow">
          <span>Esta sessão</span>
          <span className="uval">{fmt(usageData.session_usd)}</span>
        </div>
        <div className="urow">
          <span>Total histórico</span>
          <span className="uval">{fmt(usageData.total_usd)}</span>
        </div>

        <div style={{ marginTop: '18px', fontWeight: '700', color: 'var(--muted)', fontSize: '13px', textTransform: 'uppercase', letterSpacing: '.05em' }}>
          Por projeto
        </div>
        <div id="u_byproject">
          {bpKeys.length ? bpKeys.map(k => (
            <div key={k} className="urow">
              <span>{k}</span>
              <span className="uval">{fmt(bp[k])}</span>
            </div>
          )) : <div className="usec">Nenhum registro ainda.</div>}
        </div>

        <div style={{ marginTop: '18px', fontWeight: '700', color: 'var(--muted)', fontSize: '13px', textTransform: 'uppercase', letterSpacing: '.05em' }}>
          Últimos dias
        </div>
        <div id="u_byday">
          {bdKeys.length ? bdKeys.map(k => (
            <div key={k} className="urow">
              <span>{k}</span>
              <span className="uval">{fmt(bd[k])}</span>
            </div>
          )) : <div className="usec">Nenhum registro ainda.</div>}
        </div>
      </div>
    </div>
  )
}
