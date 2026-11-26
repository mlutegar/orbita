import { useState, useEffect } from 'react'

/**
 * Hook reativo genérico para uma media query CSS.
 * Ex.: const isPhone = useMediaQuery('(max-width: 767px)')
 * Atualiza automaticamente ao redimensionar / mudar orientação.
 */
export default function useMediaQuery(query) {
  const [matches, setMatches] = useState(() =>
    typeof window !== 'undefined' ? window.matchMedia(query).matches : false
  )

  useEffect(() => {
    const mq = window.matchMedia(query)
    const handler = (e) => setMatches(e.matches)
    setMatches(mq.matches)
    mq.addEventListener('change', handler)
    return () => mq.removeEventListener('change', handler)
  }, [query])

  return matches
}
