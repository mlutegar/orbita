import React, { useEffect, useRef, useState } from 'react'
import { Settings } from 'lucide-react'
import { bgTooltip, runningTasks, taskLine } from '../utils/bgTasks'

/**
 * P39 — indicador de tarefas em segundo plano de UMA aba (sidebar, rail e Visão Geral).
 * Engrenagem pequena girando + número de tarefas (diferente do ⏳ de "Claude trabalhando").
 * PC: tooltip com as tarefas e há quanto tempo rodam. Toque/clique: abre a lista.
 * Também mostra o ponto de aviso (verde = código 0, vermelho = falhou) enquanto a aba não é aberta.
 */
export default function BgBadge({ tab, size = 11 }) {
  const tasks = runningTasks(tab?.bgTasks)
  const done = tab?.bgDone
  const [open, setOpen] = useState(false)
  const [now, setNow] = useState(Date.now())
  const [pos, setPos] = useState(null)
  const btn = useRef(null)

  useEffect(() => {
    if (!tasks.length) return undefined
    const id = setInterval(() => setNow(Date.now()), open ? 1000 : 15000)
    return () => clearInterval(id)
  }, [tasks.length, open])

  useEffect(() => { if (!tasks.length) setOpen(false) }, [tasks.length])

  // Popover fixo (a sidebar tem overflow): alinhado ao botão e sempre dentro da tela.
  function placePopover() {
    const r = btn.current?.getBoundingClientRect()
    if (!r) return
    const w = Math.min(280, window.innerWidth - 16)
    setPos({ top: r.bottom + 4, left: Math.max(8, Math.min(r.left, window.innerWidth - w - 8)), width: w })
  }

  if (!tasks.length && !done) return null
  const stop = e => e.stopPropagation()

  return (
    <span className="bg-badge-wrap" onClick={stop} onMouseDown={stop} onTouchStart={stop} onTouchEnd={stop}>
      {done && !tasks.length && (
        <span className={`bg-done-dot ${done}`} data-testid="bg-done-dot" data-kind={done}
              title={done === 'ok' ? 'Tarefa em segundo plano terminou (código 0)' : 'Tarefa em segundo plano falhou'} />
      )}
      {tasks.length > 0 && (
        <button type="button" ref={btn} className="bg-badge" data-testid="bg-badge"
                title={bgTooltip(tasks, now)} aria-label={bgTooltip(tasks, now).replace(/\n/g, ', ')}
                onClick={e => { e.stopPropagation(); setNow(Date.now()); placePopover(); setOpen(o => !o) }}>
          <Settings size={size} className="bg-badge-gear" aria-hidden="true" />
          <span>{tasks.length}</span>
        </button>
      )}
      {open && tasks.length > 0 && (
        <span className="bg-badge-pop" role="dialog" data-testid="bg-badge-pop" style={pos || undefined}>
          {tasks.map(t => <span key={t.id} className="bg-badge-line">{taskLine(t, now)}</span>)}
        </span>
      )}
    </span>
  )
}
