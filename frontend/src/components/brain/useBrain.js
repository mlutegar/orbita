// Brain-P2 — configuração do Brain do projeto ATIVO. Troca de projeto => troca automática de Brain.
import { useCallback, useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { brainGetConfig } from './brainApi'

export default function useBrain() {
  const { state } = useApp()
  const tab = state.activeKey ? state.tabs[state.activeKey] : null
  const path = tab?.path || ''
  const [cfg, setCfg] = useState(null)       // null = carregando / sem projeto
  const [error, setError] = useState('')
  const seq = useRef(0)

  const reload = useCallback(() => {
    const id = ++seq.current
    if (!path) { setCfg(null); setError(''); return }
    setCfg(null); setError('')                // nunca mostra o Brain do projeto anterior
    brainGetConfig(path).then(d => {
      if (id !== seq.current) return           // resposta de um projeto que já deixou de ser o ativo
      if (d.ok) setCfg(d); else setError(d.error || 'Falha ao ler o Brain do projeto.')
    }).catch(() => { if (id === seq.current) setError('Sem resposta do Órbita.') })
  }, [path])

  useEffect(() => { reload() }, [reload])
  useEffect(() => {
    const h = () => reload()
    window.addEventListener('orbita-brain-changed', h)
    return () => window.removeEventListener('orbita-brain-changed', h)
  }, [reload])

  return { path, tab, tabKey: state.activeKey, cfg, error, reload, setCfg }
}
