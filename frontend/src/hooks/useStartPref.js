import { useSyncExternalStore, useCallback } from 'react'
import { useAuthContext } from '../context/AuthContext'
import { readStartPref, writeStartPref, startPrefKey } from '../utils/startScreen'

// P10.1.25: "Ao abrir o Órbita" — preferência por usuário (chave com o id), no armazenamento do app.
// Todas as janelas do mesmo perfil enxergam o mesmo valor (evento `storage` + notificação local).
const subs = new Set()
const notify = () => subs.forEach(f => f())
const subscribe = (fn) => {
  subs.add(fn)
  const onStorage = (e) => { if (e.key === null || (e.key || '').startsWith('orbita_start_pref')) fn() }
  window.addEventListener('storage', onStorage)
  return () => { subs.delete(fn); window.removeEventListener('storage', onStorage) }
}

export default function useStartPref() {
  const userId = useAuthContext()?.user?.id
  const pref = useSyncExternalStore(subscribe, () => readStartPref(localStorage, userId))
  const setPref = useCallback((v) => { if (writeStartPref(localStorage, userId, v)) notify() }, [userId])
  return [pref, setPref, startPrefKey(userId)]
}
