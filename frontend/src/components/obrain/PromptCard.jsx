// P10.1.7 — cartão de prompt identificado (P98 — título): texto com quebra de linha (sem rolagem horizontal), copiar/expandir/editar/executar.
// O texto é preservado byte a byte (espaços, indentação, linhas em branco, blocos de código reais). Nada aqui executa sozinho: só o botão.
import React, { createContext, useContext, useEffect, useState } from 'react'
import Icon from '../Icon'
import { copyText, oGet, oPost, PROMPT_STATUS_LABEL } from './obrainApi'
import { usePromptExec } from './promptExec'
import { useBrainCfg } from './obrainStore'
import { useApp } from '../../context/AppContext'
import ExecRunPanel from './ExecRunPanel'
import { LifecycleButton } from './PromptLifecycle'
import { PromptDeleteButton } from './PromptDelete'
import { RETRY_STATES } from './execState'
import { useExecRuns, runsFor, loadRuns } from './execStore'

const COLLAPSED_LINES = 14

export function ExecuteDialog({ project, code, title, text: initial, sourceMsg, onClose, onDone }) {
  const { cfg } = useBrainCfg()
  const exec = usePromptExec()
  const { state: app } = useApp()
  const [text, setText] = useState(initial)
  const [state, setState] = useState({ k: 'idle' })
  const snap = useExecRuns()
  const [mode, setMode] = useState(snap.pref.mode)
  const [auto, setAuto] = useState(snap.pref.auto_analyze)
  const [save, setSave] = useState(false)
  const proj = cfg?.projects?.find(p => p.path === project)
  const run = async (forceNew = false) => {
    setState({ k: 'busy' })
    const r = await exec.execute({ project, code, text: text !== initial ? text : undefined, sourceMsg, forceNew, returnMode: mode, autoAnalyze: mode === 'review' && auto, savePref: save })
    if (r.status === 'sent') { setState({ k: 'sent', r }); onDone?.(r) }
    else if (r.status === 'existing') setState({ k: 'existing', r })
    else setState({ k: 'err', msg: r.error || 'Falhou.', loc: r.status === 'needs_location' })
  }
  // o Órbita leva você à aba recém-aberta: o diálogo não pode ficar "preso" na tela do Brain
  useEffect(() => { if (state.k === 'sent' && app.screen !== 'obrain') onClose() }, [app.screen, state.k, onClose])
  useEffect(() => { if (state.k === 'sent') { const t = setTimeout(onClose, 2500); return () => clearTimeout(t) } return undefined }, [state.k, onClose])
  useEffect(() => { const f = (e) => { if (e.key === 'Escape') onClose() }; window.addEventListener('keydown', f); return () => window.removeEventListener('keydown', f) }, [onClose])
  const dir = proj?.path || project
  return (
    <div className="ob-modal" role="dialog" aria-modal="true" aria-label={`Executar ${code} no Claude Code`} data-testid="ob-exec-dialog">
      <div className="ob-modalbox ob-execbox">
        <h3 className="ob-h">Executar {code} no Claude Code</h3>
        <dl className="ob-facts">
          <dt>Projeto</dt><dd>{proj?.name || '—'}</dd>
          <dt>Diretório</dt><dd className="ob-wrap-any" data-testid="ob-exec-dir">{dir}{proj && !proj.available ? ' (indisponível neste computador)' : ''}</dd>
          <dt>Prompt</dt><dd>{code}{title ? ` — ${title}` : ''}</dd>
          <dt>Aba</dt><dd>Nova aba chamada <b>{code}</b> (renomeável depois)</dd>
          <dt>Modelo</dt><dd>Padrão do Órbita (o mesmo das abas normais)</dd>
          <dt>Ambiente</dt><dd>Claude Code com sua assinatura, nas permissões normais da aba</dd>
        </dl>
        <label className="ob-field"><span className="st-row-label">Texto que será enviado (revise; pode editar)</span>
          <textarea className="txt ob-exec-ta" rows={12} value={text} onChange={e => setText(e.target.value)} spellCheck={false} data-testid="ob-exec-text" /></label>
        <div className="st-row-desc">{text.length.toLocaleString('pt-BR')} caracteres — enviado por inteiro, sem truncar.{text !== initial ? ' (editado: o prompt salvo não muda)' : ''}</div>
        <fieldset className="ob-retfs" data-testid="ob-exec-return">
          <legend className="st-row-label">Retorno do relatório</legend>
          <label className="ob-radio"><input type="radio" name="retmode" checked={mode === 'manual'} onChange={() => { setMode('manual'); setAuto(false) }} data-testid="ob-ret-manual" />
            <span><b>Manual</b> — você decide quando enviar o resultado ao Brain.</span></label>
          <label className="ob-radio"><input type="radio" name="retmode" checked={mode === 'review'} onChange={() => setMode('review')} data-testid="ob-ret-review" />
            <span><b>Automático com revisão</b> — ao terminar, o resultado aparece na conversa; você revisa e confirma.</span></label>
          {mode === 'review' && <label className="ob-radio ob-sub"><input type="checkbox" checked={auto} onChange={e => setAuto(e.target.checked)} data-testid="ob-ret-auto" />
            <span>Analisar automaticamente, <b>sem esperar minha confirmação</b>. Consome uma interação adicional do Brain. Desligado por padrão.</span></label>}
          <label className="ob-radio ob-sub"><input type="checkbox" checked={save} onChange={e => setSave(e.target.checked)} data-testid="ob-ret-save" /><span>Salvar como minha preferência</span></label>
        </fieldset>
        {state.k === 'err' && <div className="st-msg err" role="alert" data-testid="ob-exec-err">{state.msg}</div>}
        {state.k === 'existing' && <div className="st-msg err" role="alert" data-testid="ob-exec-existing">Já existe uma execução de {code} ({state.r.run.state === 'sent' ? 'enviada' : state.r.run.state === 'opened' ? 'aberta' : 'preparada'}).
          <div className="ob-actions">
            <button className="confirm-btn" onClick={() => { exec.openTab(state.r.run.tab_key); onClose() }} data-testid="ob-exec-open-existing">Abrir a aba existente</button>
            <button className="confirm-btn" onClick={() => run(true)} data-testid="ob-exec-again">Iniciar nova tentativa</button></div></div>}
        {state.k === 'sent' && <div className="st-msg ok" role="status" data-testid="ob-exec-ok">Execução iniciada na aba <b>{code}</b>. Você continua no Brain: o acompanhamento aparece no bloco do prompt.
          <div className="ob-actions"><button className="confirm-btn ob-xbtn" onClick={() => { exec.openTab(state.r.tab_key); onClose() }} data-testid="ob-exec-goto">Abrir aba técnica</button></div></div>}
        <div className="ob-actions">
          {state.k !== 'sent' && <button className="confirm-btn ob-primary" disabled={state.k === 'busy' || !text.trim() || exec.busy} onClick={() => run(false)} data-testid="ob-exec-go">
            <Icon name="play" /> {state.k === 'busy' ? 'Iniciando…' : 'Executar no Claude Code'}</button>}
          <button className="confirm-btn" onClick={onClose} data-testid="ob-exec-close">{state.k === 'sent' ? 'Fechar' : 'Cancelar'}</button>
        </div>
      </div>
    </div>
  )
}

export default function PromptCard({ project, code, title, text, status, sourceMsg, extra, onEdit, canExecute = true, runs = [], onChanged }) {
  const [open, setOpen] = useState(false)
  const [dlg, setDlg] = useState(false)
  const [copied, setCopied] = useState(false)
  const exec = usePromptExec()
  const lines = (text || '').split('\n').length
  const long = lines > COLLAPSED_LINES
  const last = runs[runs.length - 1]
  return (
    <div className="ob-pcard" data-testid="ob-pcard" data-code={code}>
      <div className="ob-pcard-head">
        <span className="ob-pcard-id" data-testid="ob-pcard-id">{code}</span>
        <span className="ob-pcard-title ob-grow">{title}</span>
        {last?.closed_at ? <span className="ob-badge ob-muted" data-testid="ob-pcard-closed">Encerrado</span> : status && <span className="ob-badge ob-muted">{PROMPT_STATUS_LABEL[status] || status}</span>}
      </div>
      <pre className={'ob-pcard-body' + (long && !open ? ' clamp' : '')} data-testid="ob-pcard-body">{text}</pre>
      <div className="ob-actions ob-pcard-actions">
        <button className="confirm-btn" onClick={async () => { await copyText(text); setCopied(true); setTimeout(() => setCopied(false), 1500) }} data-testid="ob-pcard-copy"><Icon name="copy" /> {copied ? 'Copiado' : 'Copiar'}</button>
        {long && <button className="confirm-btn" onClick={() => setOpen(o => !o)} aria-expanded={open} data-testid="ob-pcard-expand">{open ? 'Recolher' : `Expandir (${lines} linhas)`}</button>}
        {onEdit && <button className="confirm-btn" onClick={onEdit} data-testid="ob-pcard-edit">Editar</button>}
        {canExecute && <button className="confirm-btn ob-primary" onClick={() => setDlg(true)} data-testid="ob-pcard-exec"><Icon name="play" /> Executar no Claude Code</button>}
        {last?.tab_key && <button className="confirm-btn" onClick={() => exec.openTab(last.tab_key)} data-testid="ob-pcard-goto">Ir para a aba {code}</button>}
        <LifecycleButton project={project} run={last} />
        {onChanged && code && <PromptDeleteButton project={project} code={code} onDeleted={onChanged} />}
        {extra}
      </div>
      {dlg && <ExecuteDialog project={project} code={code} title={title} text={text} sourceMsg={sourceMsg} onClose={() => setDlg(false)} onDone={onChanged} />}
    </div>
  )
}

// Bloco ```orbita-prompt``` dentro de uma mensagem do Brain. P10.1.10: o servidor JÁ registrou o prompt (código, título, estado) quando a resposta
// terminou: o bloco mostra só uma barra discreta (ID · título · estado + ações) e o texto completo com quebra de linha.
// Registrar NÃO executa: "Executar no Claude Code" continua sendo um clique explícito seguido de revisão no diálogo.
export const BrainPromptCtx = createContext(null)
// true enquanto a resposta do Brain ainda está chegando: um prompt incompleto NUNCA é registrado/executado
export const StreamCtx = createContext(false)
// refs registradas pelo servidor para esta mensagem + índice do bloco por texto
export const PromptRefsCtx = createContext({ refs: [], idxByBody: new Map() })

export function PromptDraftBlock({ code }) {
  const ctx = useContext(BrainPromptCtx)
  const streaming = useContext(StreamCtx)
  const { refs, idxByBody } = useContext(PromptRefsCtx)
  const idx = idxByBody.get(code.trim())
  const ref = idx === undefined ? null : (refs || []).find(r => r.idx === idx) || null
  const first = code.split('\n')[0].replace(/^\s*objetivo\s*:\s*/i, '').trim() || 'Prompt proposto pelo Brain'
  const [open, setOpen] = useState(false)
  const [copied, setCopied] = useState(false)
  const [dlg, setDlg] = useState(false)
  const [edit, setEdit] = useState(null)
  const [err, setErr] = useState('')
  const [live, setLive] = useState(null)         // versão editada aqui (o texto da mensagem original não muda)
  // prompt revisado/editado: o texto exibido (e enviado na execução) tem de ser o da VERSÃO ATUAL, não o do bloco original da mensagem
  useEffect(() => {
    if (!ref || !ctx || !(ref.rev > 1)) return undefined
    let alive = true
    oGet('prompts', { project: ctx.project, code: ref.code }).then(r => { const p = (r.prompts || []).find(x => x.code === ref.code); if (alive && p) setLive({ body: p.body }) })
    return () => { alive = false }
  }, [ref?.code, ref?.rev, ctx?.project])   // eslint-disable-line react-hooks/exhaustive-deps
  const shown = live?.body ?? code
  const lines = shown.split('\n').length
  const long = lines > COLLAPSED_LINES
  const title = ref?.title || first
  const snapR = useExecRuns()
  const lastRun = ref && ctx ? runsFor(snapR, ctx.project, ref.code).slice(-1)[0] : null
  const startEdit = async () => {
    setErr('')
    const r = await oGet('prompts', { project: ctx.project, code: ref.code })
    const p = (r.prompts || []).find(x => x.code === ref.code)
    if (!p) { setErr('Prompt não encontrado.'); return }
    setEdit({ body: p.body, rev: p.rev })
  }
  const saveEdit = async () => {
    const r = await oPost('prompts/update', { project: ctx.project, code: ref.code, body: edit.body, rev: edit.rev })
    if (r.ok) { setLive({ body: r.prompt.body }); setEdit(null) } else setErr(r.error || 'Não foi possível salvar.')
  }
  return (
    <div className="ob-pcard ob-pdraft" data-testid="ob-pdraft" data-code={ref?.code || ''}>
      <div className="ob-pcard-head">
        <span className="ob-pcard-id" data-testid="ob-pcard-id">{ref ? ref.code : '…'}</span>
        <span className="ob-pcard-title ob-grow">{title}</span>
        <span className="ob-badge ob-muted">{streaming ? 'recebendo…' : lastRun?.closed_at ? 'Encerrado' : ref ? (PROMPT_STATUS_LABEL[ref.status] || ref.status) : 'registrando…'}{ref?.rev > 1 ? ` · v${ref.rev}` : ''}</span>
        <button className="ob-ico" onClick={async () => { await copyText(shown); setCopied(true); setTimeout(() => setCopied(false), 1500) }} title="Copiar" aria-label="Copiar prompt" data-testid="ob-pdraft-copy"><Icon name="copy" size={14} />{copied && <span className="ob-ico-t">Copiado</span>}</button>
        {ref && !streaming && <button className="ob-ico" onClick={startEdit} title="Editar" aria-label="Editar prompt" data-testid="ob-pdraft-edit"><Icon name="edit" size={14} /></button>}
        {long && <button className="ob-ico" onClick={() => setOpen(o => !o)} aria-expanded={open} title={open ? 'Recolher' : `Expandir (${lines} linhas)`} aria-label="Expandir" data-testid="ob-pdraft-expand"><Icon name={open ? 'chevron-up' : 'chevron-down'} size={14} /></button>}
        {lastRun && !streaming && <LifecycleButton project={ctx.project} run={lastRun} compact />}
        {ctx && ctx.canExecute && ref && !streaming && <button className="ob-ico ob-ico-primary" onClick={() => setDlg(true)} title="Executar no Claude Code (você revisa antes)" data-testid="ob-pdraft-exec"><Icon name="play" size={14} /><span className="ob-ico-t">Executar</span></button>}
      </div>
      {edit
        ? <div className="ob-pcard-edit"><textarea className="txt ob-exec-ta" rows={12} value={edit.body} onChange={e => setEdit({ ...edit, body: e.target.value })} spellCheck={false} data-testid="ob-pdraft-edit-ta" />
          <div className="ob-actions"><button className="confirm-btn ob-primary" onClick={saveEdit} disabled={!edit.body.trim()}>Salvar nova versão</button><button className="confirm-btn" onClick={() => setEdit(null)}>Cancelar</button></div>
          <div className="st-row-desc">A versão anterior fica preservada no histórico do prompt.</div></div>
        : <pre className={'ob-pcard-body' + (long && !open ? ' clamp' : '')} data-testid="ob-pdraft-body">{shown}</pre>}
      {err && <div className="st-msg err" role="alert">{err}</div>}
      {ref && ctx && <PromptRuns project={ctx.project} code={ref.code} />}
      {dlg && ref && <ExecuteDialog project={ctx.project} code={ref.code} title={title} text={shown} onClose={() => setDlg(false)} />}
    </div>
  )
}

// P10.1.12: execuções (tentativas) deste prompt, acompanhadas dentro da própria conversa.
// Resultados aguardando confirmação/na fila: aparecem no FIM da conversa (ordem de chegada), como resultado recebido do agente.
const PENDING_STATES = ['pending_review', 'queued', ...RETRY_STATES]   // P10.1.12.1: análise que falhou também fica visível e recuperável no fim da conversa

export function PendingResults({ project }) {
  const snap = useExecRuns()
  useEffect(() => { loadRuns(project) }, [project])
  const runs = runsFor(snap, project).filter(r => PENDING_STATES.includes(r.report_state)).sort((a, b) => (a.finished_at || 0) - (b.finished_at || 0))
  if (!runs.length) return null
  return <div className="ob-xpending" data-testid="ob-xpending">{runs.map(r => <ExecRunPanel key={r.id} run={r} project={project} reportOnly />)}</div>
}

export function PromptRuns({ project, code }) {
  const snap = useExecRuns()
  useEffect(() => { loadRuns(project) }, [project])
  const runs = runsFor(snap, project, code)
  if (!runs.length) return null
  return <div className="ob-xruns" data-testid="ob-xruns">{runs.map((r, i) => <ExecRunPanel key={r.id} run={r} project={project} compact={i < runs.length - 1} noReport={PENDING_STATES.includes(r.report_state)} />)}</div>
}
