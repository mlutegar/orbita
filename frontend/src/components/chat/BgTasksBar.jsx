import React, { useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { BG_STATUS as STATUS, formatElapsed, shortCommand, bgCounts } from '../../utils/bgTasks'
import { fmtDur } from '../../utils/execHealth'
import { useUiActions } from '../../context/UiActionsContext'
import useIsMobile from '../../hooks/useIsMobile'
import useIgnoreBgTask from '../../hooks/useIgnoreBgTask'
import Icon from '../Icon'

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
  const isMobile = useIsMobile()
  const [collapsed, setCollapsed] = useState(isMobile)   // recolhido por padrão no celular
  const { invoke } = useUiActions()
  const ignoreTask = useIgnoreBgTask()
  const holding = tab?.bgHolding || []
  const hasRunning = tasks.some(t => t.status === 'running')

  // Ao abrir a aba (ou reconectar) busca o estado atual no servidor.
  useEffect(() => {
    if (!key) return
    apiFetch(`/api/bg_tasks?key=${encodeURIComponent(key)}`).then(r => r.json())
      .then(d => d && Array.isArray(d.tasks) && dispatch({ type: 'HANDLE_EVENT', m: { type: 'bg_tasks', key, tasks: d.tasks, waiting: d.waiting, holding: d.holding } }))
      .catch(() => {})
  }, [key, dispatch])

  useEffect(() => {
    if (!hasRunning) return undefined
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [hasRunning])

  async function stopTask(t) {
    try {
      const r = await api('/api/bg_tasks/stop', { key, id: t.id }, { noRetry: true, timeout: 15000 })
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'falhou')
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `Não foi possível parar a tarefa: ${e.message}`, kind: 'err', duration: 5000 } })
    }
  }

  const visible = tasks.filter(t => !hidden[t.id])
  const nRunning = visible.filter(t => t.status === 'running').length
  const nDone = visible.length - nRunning

  async function stopAll() {
    const ok = await invoke('confirm', {
      title: 'Parar todas as tarefas?',
      message: nRunning === 1 ? 'A tarefa em segundo plano que está rodando será interrompida.'
        : `As ${nRunning} tarefas em segundo plano que estão rodando serão interrompidas.`,
      confirmLabel: 'Parar todas', danger: true,
    })
    if (ok) for (const t of visible) if (t.status === 'running') stopTask(t)
  }
  function clearDone() {
    setHidden(h => { const n = { ...h }; for (const t of visible) if (t.status !== 'running') n[t.id] = true; return n })
  }

  if (!tab || (visible.length === 0 && !waiting)) return null

  return (
    <div className={'bg-bar' + (collapsed ? ' collapsed' : '')} data-testid="bg-bar" role="region" aria-label="Em segundo plano">
      <div className="bg-bar-head">
        <button className="bg-bar-toggle" data-testid="bg-toggle" aria-expanded={!collapsed}
          onClick={() => setCollapsed(c => !c)}>
          <span className="bg-bar-caret">{collapsed ? <Icon name="chevron-right" /> : <Icon name="chevron-down" />}</span>
          <span className="bg-bar-title">Em segundo plano</span>
          <span className="bg-bar-count" data-testid="bg-count">{bgCounts(visible)}</span>
        </button>
        {!collapsed && nDone > 0 && <button className="bg-head-btn" data-testid="bg-clear" onClick={clearDone}>Limpar concluídas</button>}
        {!collapsed && nRunning > 0 && <button className="bg-head-btn bg-stop" data-testid="bg-stop-all" onClick={stopAll}>Parar todas</button>}
      </div>
      {!collapsed && waiting && <div className="bg-wait" data-testid="bg-waiting"><span className="bg-process-spinner" /> Aguardando: {waiting}</div>}
      {!collapsed && visible.map(t => {
        const run = t.status === 'running'
        const secs = ((run ? now : (t.ended || 0) * 1000) - (t.started || 0) * 1000) / 1000
        return (
          <div key={t.id} className={`bg-row ${t.status}`} data-testid="bg-row">
            <div className="bg-row-main">
              <span className={`bg-dot ${t.status}`} title={STATUS[t.status] || t.status} />
              <span className="bg-cmd" title={t.description || t.command}>{shortCommand(t, 60)}</span>
              <span className="bg-meta">
                {run && t.ignored ? 'não esperada · ' : ''}
                {t.status === 'lost' ? 'órfã · ' : t.status === 'failed' ? 'erro · ' : ''}
                {!run && t.exit_code != null && t.exit_code !== 0 ? `cód. ${t.exit_code} · ` : ''}{formatElapsed(secs)}
                {t.updated ? ` · ativ. há ${fmtDur(((run ? now : (t.ended || t.updated) * 1000) - t.updated * 1000) / 1000)}` : ''}
              </span>
              {t.has_output && (
                <button className="bg-mini" onClick={() => setOpen(o => ({ ...o, [t.id]: !o[t.id] }))}>
                  {open[t.id] ? 'Ocultar' : 'Saída'}
                </button>
              )}
              {run && !t.ignored && holding.includes(t.id) && (
                <button className="bg-mini" data-testid="bg-ignore" onClick={() => ignoreTask(key, t)}>Não esperar esta tarefa</button>
              )}
              {run
                ? <button className="bg-mini bg-stop" onClick={() => stopTask(t)}>Parar</button>
                : <button className="bg-x" onClick={() => { setHidden(h => ({ ...h, [t.id]: true })); api('/api/bg_tasks/dismiss', { key, id: t.id }, { noRetry: true }).catch(() => {}) }} aria-label="Remover da lista" title="Remover da lista (não encerra nenhum processo)"><Icon name="x" /></button>}
            </div>
            {t.status === 'lost' && <div className="bg-orphan" data-testid="bg-orphan">O processo do Claude terminou sem avisar o fim desta tarefa. Remover da lista NÃO encerra processos; se algo ficou rodando, use Recuperar sessão (só processos com posse comprovada podem ser encerrados).</div>}
            {open[t.id] && <OutputPanel tabKey={key} task={t} />}
          </div>
        )
      })}
    </div>
  )
}
