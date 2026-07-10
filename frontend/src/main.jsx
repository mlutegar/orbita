import React from 'react'
import ReactDOM from 'react-dom/client'
import './index.css'
import App from './App'

ReactDOM.createRoot(document.getElementById('root')).render(<App />)

// Service worker — versionado pelo build (?v=) para invalidar cache antigo.
if ('serviceWorker' in navigator) {
  const v = typeof __BUILD_ID__ !== 'undefined' ? __BUILD_ID__ : '1'
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js?v=' + v).catch(() => {})
  })
}
