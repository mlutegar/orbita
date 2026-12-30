// P10.1.7 — "Executar no Claude Code": o CLIQUE do usuário autoriza UMA execução. O servidor valida projeto/diretório e grava o registro
// (prompt_runs); a aba é aberta e a mensagem enviada pelo mecanismo normal do Órbita (/api/open + /api/send, idempotentes).
import { useCallback, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import { openProject } from '../../utils/openProject'
import { buildOpenBody, baseName } from '../../utils/tabName'
import { oPost } from './obrainApi'
import { putRun, setPref } from './execStore'

const sleep = (ms) => new Promise(r => setTimeout(r, ms))

export async function sendWithRetry(key, text, msgId) {
  // a aba recém-aberta pode levar um instante para existir no servidor (404 session_not_found): repete COM O MESMO msg_id (idempotente)
  let last = null
  for (let i = 0; i < 20; i++) {
    const r = await api('/api/send', { key, text, msg_id: msgId }, { noRetry: true, timeout: 20000 }).catch(() => null)
    const j = r ? await r.json().catch(() => null) : null
    if (r && r.ok && j && j.ok) return { ok: true, msg_id: j.msg_id || msgId, duplicate: !!j.duplicate }
    last = j
    if (!r || (j && j.code === 'session_not_found')) { await sleep(500); continue }
    break
  }
  return { ok: false, error: (last && last.error) || 'O Órbita não confirmou o recebimento do prompt.' }
}

export function usePromptExec() {
  const { state, dispatch } = useApp()
  const [busy, setBusy] = useState(false)

  const openTab = useCallback((tabKey) => {
    if (!tabKey || !state.tabs?.[tabKey]) return false
    dispatch({ type: 'SET_ACTIVE_KEY', key: tabKey })
    dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    return true
  }, [state.tabs, dispatch])

  // P10.1.45: entrega UMA execução preparada. Toda falha antes do envio é registrada na própria execução, com a causa.
  const deliver = useCallback(async (project, p, stay) => {
    const run = p.run
    const fail = async (error) => {
      const r = await oPost('prompts/exec/fail', { run_id: run.id, state: 'failed', error }).catch(() => null)
      if (r?.run) putRun(project, r.run)
    }
    try {
      // por padrão o usuário PERMANECE no Brain: a aba técnica nasce normalmente, mas a tela não troca (a ação "Abrir aba técnica" fica no painel)
      if (stay && state.screen === 'obrain') dispatch({ type: 'HOLD_SCREEN', value: true })
      let openError = null
      const spy = (a) => { if (a.type === 'SET_OPEN_FAILED' && a.value) openError = a.value; dispatch(a) }
      // "Tentar de novo" reaproveita a aba já preparada; senão abre outra
      const key = p.reuse_tab_key && state.tabs?.[p.reuse_tab_key] ? p.reuse_tab_key
        : await openProject(spy, { ...buildOpenBody({ path: p.path, name: p.label, folderName: baseName(p.path) }), label: p.label, request_id: run.id })
      if (!key || key === true) {
        await fail(openError ? `a aba não abriu: ${openError.title}` : 'a aba não abriu')
        return { status: 'error', error: 'A aba de execução não abriu (veja o aviso do Órbita). Nada foi enviado.' }
      }
      // a aba recém-aberta pode ainda não estar registrada no servidor (tab_not_ready): repete a CONFIRMAÇÃO (nada foi enviado até aqui)
      let o = await oPost('prompts/exec/opened', { run_id: run.id, tab_key: key })
      for (let i = 0; i < 30 && !o.ok && o.code === 'tab_not_ready'; i++) { await sleep(500); o = await oPost('prompts/exec/opened', { run_id: run.id, tab_key: key }) }
      if (o.ok && o.run) putRun(project, o.run)
      if (!o.ok) { await fail(o.error || 'erro de envio'); return { status: 'error', error: o.error || 'Aba de outro projeto: nada foi enviado.' } }
      const s = await sendWithRetry(key, run.text, run.id)
      if (!s.ok) { await fail(`erro de envio: ${s.error}`); return { status: 'error', error: s.error, run: o.run, tab_key: key } }
      const done = await oPost('prompts/exec/sent', { run_id: run.id, msg_id: s.msg_id })
      if (done.run) putRun(project, done.run)
      return { status: 'sent', run: done.run || o.run, tab_key: key }
    } catch (e) {
      await fail('erro de envio (falha de conexão)')
      return { status: 'error', error: 'Falha de conexão: o prompt não foi confirmado como enviado.' }
    }
  }, [dispatch, state.screen, state.tabs])

  const release = () => { setBusy(false); setTimeout(() => dispatch({ type: 'HOLD_SCREEN', value: false }), 4000) }

  /** Resultado: {status:'sent'|'existing'|'needs_location'|'error', run?, error?} */
  const execute = useCallback(async ({ project, code, text, sourceMsg, forceNew = false, returnMode, autoAnalyze, savePref = false, stay = true }) => {
    if (busy) return { status: 'error', error: 'Já há uma execução sendo iniciada.' }
    setBusy(true)
    try {
      const p = await oPost('prompts/exec', { project, code, text, source_msg: sourceMsg, force_new: forceNew, return_mode: returnMode, auto_analyze: autoAnalyze, save_pref: savePref })
      if (!p.ok) return p.code === 'project_unavailable' ? { status: 'needs_location', error: p.error } : { status: 'error', error: p.error || 'Falhou.' }
      if (p.pref) setPref(p.pref)
      putRun(project, p.run)
      if (p.run.existing && !forceNew) return { status: 'existing', run: p.run }
      return await deliver(project, p, stay)
    } finally { release() }
  }, [busy, dispatch, deliver])   // eslint-disable-line react-hooks/exhaustive-deps

  /** P10.1.45: "Tentar de novo" (falhou antes de começar). O servidor garante uma única execução ativa por prompt. */
  const retry = useCallback(async (project, runId) => {
    if (busy) return { status: 'error', error: 'Já há uma execução sendo iniciada.' }
    setBusy(true)
    try {
      const p = await oPost('prompts/exec/retry', { run_id: runId })
      if (!p.ok) return { status: 'error', error: p.error || 'Falhou.' }
      putRun(project, p.run)
      if (p.run.existing) return { status: 'existing', run: p.run }
      return await deliver(project, p, true)
    } catch { return { status: 'error', error: 'Falha de conexão; tente de novo.' } } finally { release() }
  }, [busy, dispatch, deliver])   // eslint-disable-line react-hooks/exhaustive-deps

  const cancel = useCallback((runId) => oPost('prompts/exec/fail', { run_id: runId, state: 'cancelled', error: 'cancelado pelo usuário' }), [])
  return { execute, retry, cancel, openTab, busy }
}
