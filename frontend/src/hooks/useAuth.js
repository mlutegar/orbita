/**
 * useAuth — gerencia estado de autenticação do usuário.
 *
 * Fluxo:
 *  1. Na montagem, chama GET /api/auth/me
 *  2. Se 200 → usuário autenticado (state.user preenchido)
 *  3. Se 401 e db_enabled → mostra tela de login
 *  4. Se 401 e !db_enabled → modo legado sem login (sempre autenticado)
 *
 * Uso:
 *   const { user, loading, dbEnabled, login, logout } = useAuth()
 */
import { useState, useEffect, useCallback } from 'react'

export default function useAuth() {
  const [user, setUser]           = useState(null)
  const [loading, setLoading]     = useState(true)
  const [dbEnabled, setDbEnabled] = useState(false)

  const checkAuth = useCallback(async () => {
    try {
      const res = await fetch('/api/auth/me', { credentials: 'same-origin' })
      const data = await res.json()
      if (res.ok) {
        setUser(data)
        setDbEnabled(data.db_enabled ?? false)
      } else {
        setUser(null)
        setDbEnabled(data.db_enabled ?? false)
      }
    } catch {
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    checkAuth()
  }, [checkAuth])

  const login = useCallback((userData) => {
    setUser(userData)
  }, [])

  const logout = useCallback(async () => {
    try {
      await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' })
    } catch {}
    setUser(null)
  }, [])

  return { user, loading, dbEnabled, login, logout, refetch: checkAuth }
}
