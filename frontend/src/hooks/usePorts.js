import { useCallback } from 'react'
import { useApp } from '../context/AppContext'
import { api, apiFetch } from '../api'

// ─── Mapa de portas conhecidas → nome do serviço (fonte única) ───────────────
export const SERVICE_NAMES = {
  80: 'HTTP', 443: 'HTTPS', 1080: 'SOCKS', 2222: 'SSH-Alt', 3000: 'React/Node',
  3001: 'React', 3306: 'MySQL', 4000: 'Phoenix', 4200: 'Angular',
  5000: 'Flask', 5001: 'Python', 5173: 'Vite', 5174: 'Vite', 5432: 'PostgreSQL',
  6379: 'Redis', 7000: 'Cassandra', 8000: 'FastAPI/Django', 8001: 'API',
  8080: 'HTTP-Alt', 8081: 'HTTP-Alt', 8083: 'HTTP-Alt', 8443: 'HTTPS-Alt',
  8888: 'Jupyter', 9000: 'PHP-FPM', 9200: 'Elasticsearch', 27017: 'MongoDB',
}

/** Valida um número de porta (1–65535). */
export function isValidPort(n) {
  const p = typeof n === 'string' ? parseInt(n, 10) : n
  return Number.isInteger(p) && p >= 1 && p <= 65535
}

/** Analisa uma string livre ("3000, 8080 5173") em portas válidas únicas. */
export function parsePorts(raw) {
  return [...new Set(
    String(raw || '')
      .split(/[\s,;]+/)
      .map(s => parseInt(s, 10))
      .filter(isValidPort)
  )]
}

const sleep = (ms) => new Promise(r => setTimeout(r, ms))

/**
 * Hook central de portas — fonte única de save/validate/health/history/detect/conflict.
 * Evita duplicação entre ProjectPortsBar e PortEditSheet.
 */
export default function usePorts() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const ports = tabs[activeKey]?.ports || []

  // Persiste lista (asDefault=true → server-side/_manual_keys; false → só a aba)
  const savePorts = useCallback(async (newPorts, asDefault = true) => {
    if (asDefault) {
      await api('/api/ports/project', { key: activeKey, ports: newPorts })
    }
    dispatch({ type: 'UPDATE_TAB_PORTS', key: activeKey, ports: newPorts })
  }, [activeKey, dispatch])

  // Histórico (recentes). Backend retorna { history: [...] }.
  const fetchHistory = useCallback(async () => {
    if (!activeKey) return []
    try {
      const r = await apiFetch('/api/ports/history?key=' + encodeURIComponent(activeKey))
      const j = await r.json()
      return j.history || j.ports || []
    } catch { return [] }
  }, [activeKey])

  // Health de todas as portas registradas → { "porta": bool }
  const fetchHealth = useCallback(async () => {
    if (!activeKey) return {}
    try {
      const r = await apiFetch('/api/ports/health?key=' + encodeURIComponent(activeKey))
      const j = await r.json()
      return j.health || {}
    } catch { return {} }
  }, [activeKey])

  // Health de uma porta específica com retry/backoff (serviço recém-iniciado demora).
  // tries=[0,1500,3000] → verifica 3x; para no primeiro sucesso.
  const checkPortHealth = useCallback(async (port, delays = [0, 1500, 3000], onTry) => {
    for (let i = 0; i < delays.length; i++) {
      if (delays[i]) await sleep(delays[i])
      onTry?.(i + 1, delays.length)
      const h = await fetchHealth()
      const ok = h[port] === true || h[String(port)] === true
      if (ok) return true
    }
    return false
  }, [fetchHealth])

  // Detecta portas em execução ligadas ao projeto
  const detectPorts = useCallback(async () => {
    if (!activeKey) return []
    try {
      const r = await apiFetch('/api/ports/detect?key=' + encodeURIComponent(activeKey))
      const j = await r.json()
      return j.ports || []
    } catch { return [] }
  }, [activeKey])

  // Checa se outra aba/projeto já usa a porta. Retorna owner_project ou null.
  const checkConflict = useCallback(async (port) => {
    try {
      const r = await apiFetch('/api/ports/conflict_info?port=' + encodeURIComponent(port))
      const j = await r.json()
      return j.owner_project || null
    } catch { return null }
  }, [])

  return {
    ports, activeKey,
    savePorts, fetchHistory, fetchHealth, checkPortHealth,
    detectPorts, checkConflict,
    isValidPort, parsePorts,
  }
}
