import React, { useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { BG_STATUS as STATUS, formatElapsed, finishedSince } from '../../utils/bgTasks'

/** Saída ao vivo de UMA tarefa: consulta o servidor a cada 1,5 s enquanto aberta e rodando. */
function OutputPanel({ tabKey, task }) {
  const [text, setText] = useState('')
  const [hasOutput, setHasOutput] = useState(true)
  const offset = useRef(null)
  const box = useRef(null)
  const stick = useRef(true)
  const running = task.status === 'running'

  useEffect(() => {
    let stop = false
    let timer = null
    async function tick() {
      try {
        const q = `/api/bg_tasks/output?key=${encodeURIComponent(tabKey)}&id=${encodeURIComponent(task.id)}`
          + (offset.current != null ? `&offset=${offset.current}` : '')
        const d = await apiFetch(q).then(r => r.json())
        if (stop) return
        setHasOutput(d.has_output !== false)
        offset.current = d.size ?? offset.current
        if (d.reset) setText(d.text || '')
        else if (d.text) setText(t => (t + d.text).slice(-60000))
      } catch { /* sem rede: tenta no próximo ciclo */ }
      if (!stop && running) timer = setTimeout(tick, 1500)
    }
    tick()
    return () => { stop = true; clearTimeout(timer) }
  }, [tabKey, task.id, running])

  // Auto-scroll: acompanha o fim, a menos que o usuário tenha rolado para cima.
  useEffect(() => {
    const el = box.current
    if (el && stick.current) el.scrollTop = el.scrollHeight
  }, [text])

  function onScroll() {
    const el = box.current
    if (el) stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 24
  }

  return (
    <pre ref={box} onScroll={onScroll} className="bg-out" data-testid="bg-output">
      {text || (hasOutput ? (running ? 'Aguardando saída…' : '(sem saída)') : 'Esta tarefa não informou um arquivo de saída.')}
    </pre>
  )
}

export default function BgTasksBar() {
  const { state, dispatch } = useApp()
  const key = state.activeKey
  const tab = key ? state.tabs[key] : null
  const tasks = tab?.bgTasks || []
  const waiting = tab?.bgWaiting || null
  const [open, setOpen] = useState({})        // id -> painel de saída aberto
  const [hidden, setHidden] = useState({})    // id -> dispensada
  const [now, setNow] = useState(Date.now())
  const prev = useRef({})
  const hasRunning = tasks.some(t => t.status === 'running')

  // Ao abrir a aba (ou reconectar) busca o estado atual no servidor.
  useEffect(() => {
    if (!key) return
    apiFetch(`/api/bg_tasks?key=${encodeURIComponent(key)}`).then(r => r.json())
      .then(d => d && Array.isArray(d.tasks) && dispatch({ type: 'HANDLE_EVENT', m: { type: 'bg_tasks', key, tasks: d.tasks, waiting: d.waiting } }))
      .catch(() => {})
  }, [key, dispatch])

  useEffect(() => {
    if (!hasRunning) return undefined
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [hasRunning])

  // Aviso quando uma tarefa termina (na aba + notificação do navegador se a tela não está visível).
  useEffect(() => {
    for (const t of finishedSince(prev.current, tasks)) {
      const code = t.exit_code != null ? ` (código ${t.exit_code})` : ''
      const ok = t.status === 'completed' && (t.exit_code == null || t.exit_code === 0)
      dispatch({ type: 'SET_FLASH', flash: {
        text: `${ok ? '✅' : t.status === 'stopped' ? '⏹️' : '❌'} Tarefa ${STATUS[t.status].toLowerCase()}: ${t.description}${code}`,
        kind: ok ? 'ok' : 'warn', duration: 6000 } })
      try {
        if (document.visibilityState !== 'visible' && 'Notification' in window && Notification.permission === 'granted') {
          new Notification('Tarefa em segundo plano terminou', { body: t.description, tag: 'bg-' + t.id })
        }
      } catch { /* Safari pode bloquear */ }
    }
    for (const t of tasks) prev.current[t.id] = t.status
  }, [tasks, dispatch])

  async function stopTask(t) {
    try {
      const r = await api('/api/bg_tasks/stop', { key, id: t.id }, { noRetry: true, timeout: 15000 })
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'falhou')
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `❌ Não foi possível parar a tarefa: ${e.message}`, kind: 'err', duration: 5000 } })
    }
  }

  const visible = tasks.filter(t => !hidden[t.id])
  if (!tab || (visible.length === 0 && !waiting)) return null

  return (
    <div className="bg-bar" data-testid="bg-bar" role="region" aria-label="Em segundo plano">
      <div className="bg-bar-head">
        <span className="bg-bar-title">Em segundo plano</span>
        {waiting && <span className="bg-wait" data-testid="bg-waiting"><span className="bg-process-spinner" /> Aguardando: {waiting}</span>}
      </div>
      {visible.map(t => {
        const run = t.status === 'running'
        const secs = ((run ? now : (t.ended || 0) * 1000) - (t.started || 0) * 1000) / 1000
        return (
          <div key={t.id} className={`bg-row ${t.status}`}>
            <div className="bg-row-main">
              <span className={`bg-dot ${t.status}`} />
              <span className="bg-cmd" title={t.command || t.description}>{t.command || t.description}</span>
              <span className="bg-meta">
                {STATUS[t.status] || t.status}
                {!run && t.exit_code != null ? ` · código ${t.exit_code}` : ''} · {formatElapsed(secs)}
              </span>
            </div>
            <div className="bg-row-actions">
              {t.has_output && (
                <button onClick={() => setOpen(o => ({ ...o, [t.id]: !o[t.id] }))}>
                  {open[t.id] ? 'Ocultar saída' : 'Ver saída'}
                </button>
              )}
              {run
                ? <button className="bg-stop" onClick={() => stopTask(t)}>Parar</button>
                : <button onClick={() => setHidden(h => ({ ...h, [t.id]: true }))} aria-label="Dispensar">✕</button>}
            </div>
            {open[t.id] && <OutputPanel tabKey={key} task={t} />}
          </div>
        )
      })}
    </div>
  )
}
