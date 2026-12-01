import { useEffect, useRef } from 'react'
import { useApp } from '../context/AppContext'
import { apiFetch } from '../api'
import { finishedSince, finishNotice, runningTasks, taskOk, toastText, shortCommand } from '../utils/bgTasks'
import { bgToasts } from '../utils/bgToastStore'
import BgToastStack from './BgToastStack'

/**
 * P39 — host global das tarefas em segundo plano (vale para TODAS as abas, não só a ativa):
 *  - carrega o estado das tarefas de todas as abas ao abrir/reconectar (sidebar e Visão Geral);
 *  - avisa quando uma tarefa termina: notificação do sistema (PWA/navegador) se a tela não está
 *    visível ou a aba não está aberta; senão, aviso dentro do app com o botão "Abrir";
 *  - abre a aba certa ao tocar na notificação (mensagem do service worker ou ?tab= na URL).
 * No PC o aviso da bandeja/barra de menu vem do servidor (claude_web.bg_finish_notice).
 */
export default function BgTasksHost() {
  const { state, dispatch } = useApp()
  const prev = useRef({})          // `${key}|${id}` -> status
  const stateRef = useRef(state)
  stateRef.current = state

  function openTab(key) {
    if (!stateRef.current.tabs[key]) return
    dispatch({ type: 'SWITCH_TAB', key })
    dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }

  // Estado inicial de todas as abas (e de novo ao reconectar o SSE).
  useEffect(() => {
    if (state.sseDisconnected) return
    apiFetch('/api/bg_tasks/all').then(r => r.json()).then(d => {
      for (const t of d?.tabs || []) dispatch({ type: 'HANDLE_EVENT', m: t })
    }).catch(() => {})
  }, [state.sseDisconnected, dispatch])

  // Toque na notificação: o service worker avisa a janela aberta.
  useEffect(() => {
    const onMsg = e => { if (e.data?.type === 'orbita-open-tab' && e.data.key) openTab(e.data.key) }
    const onEvt = e => openTab(e.detail)
    navigator.serviceWorker?.addEventListener('message', onMsg)
    window.addEventListener('orbita-open-tab', onEvt)
    return () => {
      navigator.serviceWorker?.removeEventListener('message', onMsg)
      window.removeEventListener('orbita-open-tab', onEvt)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // App aberto por um toque na notificação (nenhuma janela existia): ?tab=<chave>
  const wantTab = useRef(new URLSearchParams(window.location.search).get('tab'))
  useEffect(() => {
    const k = wantTab.current
    if (k && state.tabs[k]) {
      wantTab.current = null
      openTab(k)
      try { window.history.replaceState(null, '', window.location.pathname) } catch { /* ok */ }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.tabs])

  // Pede permissão de notificação na primeira tarefa em segundo plano (momento de contexto).
  const asked = useRef(false)
  const anyRunning = Object.values(state.tabs).some(tb => runningTasks(tb.bgTasks).length > 0)
  useEffect(() => {
    if (!anyRunning || asked.current || !('Notification' in window)) return
    asked.current = true
    if (Notification.permission === 'default') Notification.requestPermission().catch(() => {})
  }, [anyRunning])

  // Detecta fim de tarefa em qualquer aba.
  useEffect(() => {
    const seen = prev.current
    for (const [key, tb] of Object.entries(state.tabs)) {
      const tasks = tb.bgTasks || []
      const before = {}
      for (const t of tasks) before[t.id] = seen[`${key}|${t.id}`]
      for (const t of finishedSince(before, tasks)) announce(key, tb, t)
      for (const t of tasks) seen[`${key}|${t.id}`] = t.status
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.tabs])

  function announce(key, tb, t) {
    const { title, body } = finishNotice(tb.name, t)
    const canNotify = 'Notification' in window && Notification.permission === 'granted'
    if (document.visibilityState !== 'visible' && canNotify) { systemNotify(key, t, title, body); return }
    // P40: aviso pequeno de uma linha no topo (nunca o comando inteiro/heredoc)
    bgToasts.push({ key, ok: taskOk(t), text: toastText(t, 40), title: `${tb.name || 'Aba'} — ${shortCommand(t, 120)}` })
  }

  return <BgToastStack onOpen={t => openTab(t.key)} />
}

async function systemNotify(key, t, title, body) {
  const opts = { body, tag: `bg-${key}-${t.id}`, icon: '/icon-192.png', data: { key } }
  try {
    const reg = await navigator.serviceWorker?.getRegistration()
    if (reg) { await reg.showNotification(title, opts); return }
    const n = new Notification(title, opts)
    n.onclick = () => { window.focus(); window.dispatchEvent(new CustomEvent('orbita-open-tab', { detail: key })); n.close() }
  } catch { /* Safari pode bloquear */ }
}
