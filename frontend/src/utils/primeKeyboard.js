// iOS/Android só abrem o teclado se o focus() acontece DENTRO do gesto de toque.
// Os modais montam o campo de nome depois do clique, então o focus() deles não abre o
// teclado. Aqui focamos um input temporário no próprio clique; quando o campo real
// monta e recebe o foco, o teclado já está aberto e continua aberto.
let tmp = null

export function primeKeyboard() {
  try {
    if (typeof document === 'undefined' || tmp) return
    const el = document.createElement('input')
    el.setAttribute('aria-hidden', 'true')
    el.tabIndex = -1
    el.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;font-size:16px;pointer-events:none'
    document.body.appendChild(el)
    el.focus({ preventScroll: true })
    tmp = el
    setTimeout(releaseKeyboardPrime, 1500)   // rede de segurança se o modal não abrir
  } catch { /* sem teclado virtual: ignora */ }
}

export function releaseKeyboardPrime() {
  if (!tmp) return
  try { tmp.remove() } catch { /* já removido */ }
  tmp = null
}
