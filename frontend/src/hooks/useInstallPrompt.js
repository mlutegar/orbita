import { useEffect, useState } from 'react'

/**
 * Captura o evento beforeinstallprompt (Android/Chrome) para permitir um
 * botão "Instalar" próprio. Retorna { canInstall, promptInstall }.
 * No iOS o evento não existe (instalação é via "Adicionar à Tela de Início").
 */
export default function useInstallPrompt() {
  const [deferred, setDeferred] = useState(null)

  useEffect(() => {
    function onPrompt(e) {
      e.preventDefault()
      setDeferred(e)
    }
    function onInstalled() {
      setDeferred(null)
    }
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalled)
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt)
      window.removeEventListener('appinstalled', onInstalled)
    }
  }, [])

  async function promptInstall() {
    if (!deferred) return
    deferred.prompt()
    try { await deferred.userChoice } catch {}
    setDeferred(null)
  }

  return { canInstall: !!deferred, promptInstall }
}
