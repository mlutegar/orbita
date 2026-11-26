/**
 * useAutoHideScrollbar — mostra a scrollbar discreta (.sb-scroll) durante a
 * rolagem ativa e a esconde pouco depois que o usuário para.
 *
 * Resolve o caso touch (onde :hover não existe) e dá feedback de rolagem em
 * qualquer plataforma. Adiciona/remove a classe `.scrolling` no elemento.
 *
 * Uso:
 *   const ref = useAutoHideScrollbar()
 *   <div ref={ref} className="sb-scroll" style={{ overflowY: 'auto' }}>…</div>
 *
 * @param {number} hideDelay  ms até esconder após o último evento de scroll.
 */
import { useEffect, useRef } from 'react'

export default function useAutoHideScrollbar(hideDelay = 800) {
  const ref = useRef(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    let timer = null
    const onScroll = () => {
      el.classList.add('scrolling')
      if (timer) clearTimeout(timer)
      timer = setTimeout(() => el.classList.remove('scrolling'), hideDelay)
    }
    el.addEventListener('scroll', onScroll, { passive: true })
    return () => {
      el.removeEventListener('scroll', onScroll)
      if (timer) clearTimeout(timer)
    }
  }, [hideDelay])

  return ref
}
