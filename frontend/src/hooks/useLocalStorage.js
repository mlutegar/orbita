import { useState, useEffect } from 'react'

/**
 * useLocalStorage(key, defaultValue)
 *
 * Substitui o padrão repetitivo de:
 *   useState(() => { try { return JSON.parse(localStorage.getItem(k)) ?? def } catch { return def } })
 *   useEffect(() => { try { localStorage.setItem(k, JSON.stringify(v)) } catch {} }, [v])
 *
 * Valores string são guardados sem JSON.stringify para manter compatibilidade.
 */
export default function useLocalStorage(key, defaultValue) {
  const [value, setValue] = useState(() => {
    try {
      const raw = localStorage.getItem(key)
      if (raw === null) return defaultValue
      // Strings simples (ex.: '1', '0') — mantém como está se defaultValue for boolean
      if (typeof defaultValue === 'boolean') return raw === '1'
      if (typeof defaultValue === 'number') return Number(raw)
      if (typeof defaultValue === 'string') return raw
      return JSON.parse(raw)
    } catch {
      return defaultValue
    }
  })

  useEffect(() => {
    try {
      if (typeof value === 'boolean') localStorage.setItem(key, value ? '1' : '0')
      else if (typeof value === 'string' || typeof value === 'number') localStorage.setItem(key, String(value))
      else localStorage.setItem(key, JSON.stringify(value))
    } catch {}
  }, [key, value])

  return [value, setValue]
}
