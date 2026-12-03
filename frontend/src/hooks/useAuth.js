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
import { useState, useEffect, useCallback, useRef } from 'react'
import { onUnauthorized, resetUnauthorized } from '../utils/authEvents'

export default function useAuth() {
  const [user, setUser]           = useState(null)
  const [loading, setLoading]     = useState(true)
  const [dbEnabled, setDbEnabled] = useState(false)
  const [offline, setOffline]     = useState(false)   // servidor não respondeu
  const [expired, setExpired]     = useState(false)   // tinha sessão e o servidor a recusou
  const hadUser = useRef(false)
  const dbRef = useRef(false)

  const checkAuth = useCallback(async () => {
    try {
      const res = await fetch('/api/auth/me', { credentials: 'same-origin' })
      const data = await res.json()
      setOffline(false)
      if (res.ok) {
        hadUser.current = true
        setExpired(false)
        setUser(data)
        setDbEnabled(data.db_enabled ?? false)
        dbRef.current = data.db_enabled ?? false
      } else {
        if (hadUser.current && res.status === 401) setExpired(true)
        hadUser.current = false
        setUser(null)
        setDbEnabled(data.db_enabled ?? false)
        dbRef.current = data.db_enabled ?? false
      }
    } catch {
      // Sem resposta do servidor: com sessão já aberta, ignora (falha passageira); no 1º carregamento, mostra "sem conexão".
      if (!hadUser.current) setOffline(true)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    checkAuth()
  }, [checkAuth])

  // Ao voltar para a aba/janela, confere se a sessão ainda vale (no máx. 1x a cada 30 s).
  useEffect(() => {
    let last = 0
    const onVis = () => {
      if (document.visibilityState !== 'visible' || !hadUser.current || Date.now() - last < 30000) return
      last = Date.now()
      checkAuth()
    }
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [checkAuth])

  // P54: qualquer rota que devolver 401 com sessão aberta confere /api/auth/me UMA vez;
  // se a sessão acabou, cai na tela de login ("sessão expirada") em vez de quebrar a tela.
  useEffect(() => onUnauthorized(() => {
    if (hadUser.current && dbRef.current) checkAuth()
  }), [checkAuth])

  const login = useCallback((userData) => {
    resetUnauthorized()
    hadUser.current = true
    setExpired(false)
    setUser(userData)
  }, [])

  const logout = useCallback(async () => {
    try {
      await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' })
    } catch {}
    hadUser.current = false   // saída voluntária: não é "sessão expirada"
    setUser(null)
  }, [])

  return { user, loading, dbEnabled, offline, expired, login, logout, refetch: checkAuth }
}
