import { useEffect } from 'react'
import { api, T } from '../api'
import { useUiActions } from '../context/UiActionsContext'

/**
 * Ações de ciclo de vida do app (reiniciar / encerrar o servidor) expostas
 * globalmente via UiActions. Antes viviam dentro da PickerScreen e só
 * funcionavam porque aquela tela ficava montada — aqui o registro é feito num
 * ponto global (App), sem acoplamento implícito a nenhuma tela.
 *
 * Usa o diálogo de confirmação do app (`invoke('confirm', …)`) no lugar do
 * `window.confirm` nativo.
 */
export default function useAppLifecycle() {
  const { register, invoke } = useUiActions()

  useEffect(() => register('restartApp', async () => {
    const ok = await invoke('confirm', {
      title: 'Reiniciar aplicação',
      message: 'O servidor vai recarregar com as últimas alterações.',
      confirmLabel: 'Reiniciar',
      danger: true,
    })
    if (!ok) return
    api('/api/restart', {}).catch(() => {})
    document.body.innerHTML = '<div id="restartmsg" style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">🔄 Reiniciando...<br><br><span style="font-size:16px;color:#8bc34a">Reconectando automaticamente...</span></div>'
    const deadline = Date.now() + 120_000
    function pollRestart() {
      if (Date.now() > deadline) {
        document.body.innerHTML = '<div style="padding:40px;text-align:center;font-size:18px;color:#ef4444">❌ Não foi possível reconectar.<br><br><button onclick="location.reload()" style="margin-top:16px;padding:10px 24px;font-size:16px;background:#3b82f6;color:#fff;border:none;border-radius:10px;cursor:pointer">Tentar novamente</button></div>'
        return
      }
      fetch('/api/projects?t=' + encodeURIComponent(T))
        .then(() => location.reload())
        .catch(() => setTimeout(pollRestart, 1500))
    }
    setTimeout(pollRestart, 1000)
  }), [register, invoke])

  useEffect(() => register('shutdownApp', async () => {
    const ok = await invoke('confirm', {
      title: 'Encerrar aplicação',
      message: 'O servidor no PC vai desligar e você precisará iniciá-lo de novo.',
      confirmLabel: 'Encerrar',
      danger: true,
    })
    if (!ok) return
    api('/api/shutdown', {}).catch(() => {})
    document.body.innerHTML = '<div style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">⏻ Aplicação encerrada.<br><br>Você já pode fechar esta aba.</div>'
  }), [register, invoke])
}
