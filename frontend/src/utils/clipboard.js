// Copia texto para a área de transferência de forma robusta.
//
// O caminho moderno (navigator.clipboard) só existe em contexto seguro
// (https ou localhost). No celular o app é aberto por http://IP:8765 — contexto
// INSEGURO — onde navigator.clipboard é undefined. Por isso caímos no fallback
// clássico (textarea + execCommand('copy')), que funciona em HTTP de rede.
//
// Retorna true se a cópia foi bem-sucedida, false caso contrário.
export async function copyToClipboard(text) {
  if (!text) return false

  // Caminho moderno: só confiável em contexto seguro.
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      // cai no fallback abaixo
    }
  }

  // Fallback universal (HTTP em rede, incluindo o celular via Tailscale).
  try {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', '')
    ta.style.position = 'fixed'
    ta.style.top = '-1000px'
    ta.style.left = '-1000px'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.focus()
    ta.select()
    ta.setSelectionRange(0, text.length)  // iOS precisa do range explícito
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}
