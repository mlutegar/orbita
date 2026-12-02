import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import Icon from './Icon'
import { bgToasts } from '../utils/bgToastStore'
import { splitToasts } from '../utils/bgTasks'

const LIFETIME_MS = 5000
const DISMISS_PX = 60

/** Um aviso de uma linha. Some em 5 s, tocar abre a aba, arrastar para o lado dispensa. */
function ToastItem({ toast, onOpen }) {
  const [dx, setDx] = useState(0)
  const drag = useRef(null)
  const moved = useRef(false)
  const dismiss = () => bgToasts.dismiss(toast.id)

  useEffect(() => {
    const id = setTimeout(dismiss, LIFETIME_MS)
    return () => clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [toast.id])

  function down(e) {
    drag.current = e.clientX
    moved.current = false
    try { e.currentTarget.setPointerCapture(e.pointerId) } catch { /* ok */ }
  }
  function move(e) {
    if (drag.current == null) return
    const d = e.clientX - drag.current
    if (Math.abs(d) > 6) moved.current = true
    setDx(d)
  }
  function up() {
    if (drag.current == null) return
    drag.current = null
    if (Math.abs(dx) > DISMISS_PX) dismiss()
    else setDx(0)
  }
  function click() {
    if (moved.current) return
    dismiss()
    onOpen(toast)
  }

  return (
    <div
      className={'bg-toast ' + (toast.ok ? 'ok' : 'fail')}
      data-testid="bg-toast"
      role="status"
      title={toast.title}
      style={{ transform: `translateX(${dx}px)`, opacity: Math.max(0.2, 1 - Math.abs(dx) / 220), transition: drag.current == null ? 'transform .15s, opacity .15s' : 'none' }}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
      onClick={click}
    >
      <Icon name={toast.ok ? 'done' : 'error'} /><span className="bg-toast-text">{toast.text}</span>
    </div>
  )
}

/** Pilha no topo (respeita a área segura): no máximo 3 avisos; o resto vira "+N". */
export default function BgToastStack({ onOpen }) {
  const list = useSyncExternalStore(bgToasts.subscribe, bgToasts.get)
  if (!list.length) return null
  const { visible, extra } = splitToasts(list)
  return (
    <div className="bg-toast-stack" data-testid="bg-toast-stack" aria-live="polite">
      {visible.map(t => <ToastItem key={t.id} toast={t} onOpen={onOpen} />)}
      {extra > 0 && <div className="bg-toast-more" data-testid="bg-toast-more">+{extra}</div>}
    </div>
  )
}
