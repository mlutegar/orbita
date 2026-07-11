import { useEffect } from 'react'

/**
 * Ajusta --app-height à altura REAL visível (visualViewport) para que, quando o
 * teclado do iOS abrir, o input + a bottom-nav subam e fiquem acima do teclado.
 * Sem visualViewport (desktop antigo), o CSS usa o fallback 100%.
 */
export default function useViewportHeight() {
  useEffect(() => {
    const vv = window.visualViewport
    const root = document.documentElement

    function apply() {
      const h = vv ? vv.height : window.innerHeight
      root.style.setProperty('--app-height', h + 'px')
      // Teclado aberto = viewport visível bem menor que a janela.
      const kbOpen = vv ? (window.innerHeight - vv.height > 120) : false
      document.body.classList.toggle('kb-open', kbOpen)
      // Reforço: se o iOS tiver rolado o layout viewport ao abrir o teclado,
      // volta ao topo para o #root ficar alinhado com a área visível.
      if ((window.scrollX || window.scrollY) && window.scrollTo) {
        window.scrollTo(0, 0)
      }
    }

    apply()
    if (vv) {
      vv.addEventListener('resize', apply)
      vv.addEventListener('scroll', apply)
    }
    window.addEventListener('resize', apply)
    window.addEventListener('orientationchange', apply)

    return () => {
      if (vv) {
        vv.removeEventListener('resize', apply)
        vv.removeEventListener('scroll', apply)
      }
      window.removeEventListener('resize', apply)
      window.removeEventListener('orientationchange', apply)
    }
  }, [])
}
