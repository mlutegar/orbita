import './utils/windowScope'   // P1.4: precisa vir ANTES de qualquer leitura de localStorage
import React, { useEffect } from 'react'
import ReactDOM from 'react-dom/client'
import './index.css'
import './files.css'
import App from './App'

// Haptic universal: vibração sutil em qualquer botão habilitado tocado.
// Componentes que precisam de padrão customizado (ex.: permissões com [8,40,8])
// sobrescrevem isso no handler de click — o navigator.vibrate com nova chamada
// interrompe a anterior.
function HapticRoot({ children }) {
  useEffect(() => {
    function onTouch(e) {
      if (e.target.closest('button:not([disabled])')) {
        navigator.vibrate?.(8)
      }
    }
    document.addEventListener('touchstart', onTouch, { passive: true })
    return () => document.removeEventListener('touchstart', onTouch)
  }, [])
  return children
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <HapticRoot>
    <App />
  </HapticRoot>
)

// Service worker — versionado pelo build (?v=) para invalidar cache antigo.
if ('serviceWorker' in navigator) {
  const v = typeof __BUILD_ID__ !== 'undefined' ? __BUILD_ID__ : '1'
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js?v=' + v).catch(() => {})
  })
}
