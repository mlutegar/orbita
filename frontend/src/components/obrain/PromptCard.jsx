// P10.1.7 — cartão de prompt identificado (P98 — título): texto com quebra de linha (sem rolagem horizontal), copiar/expandir/editar/executar.
// O texto é preservado byte a byte (espaços, indentação, linhas em branco, blocos de código reais). Nada aqui executa sozinho: só o botão.
import React, { createContext, useContext, useEffect, useState } from 'react'
import Icon from '../Icon'
import { copyText, PROMPT_STATUS_LABEL } from './obrainApi'
import { usePromptExec } from './promptExec'
import { useBrainCfg } from './obrainStore'
import { useApp } from '../../context/AppContext'

const COLLAPSED_LINES = 14

export function ExecuteDialog({ project, code, title, text: initial, sourceMsg, onClose, onDone }) {
  const { cfg } = useBrainCfg()
  const exec = usePromptExec()
  const { state: app } = useApp()
  const [text, setText] = useState(initial)
  const [state, setState] = useState({ k: 'idle' })
  const proj = cfg?.projects?.find(p => p.path === project)
  const run = async (forceNew = false) => {
    setState({ k: 'busy' })
    const r = await exec.execute({ project, code, text: text !== initial ? text : undefined, sourceMsg, forceNew })
    if (r.status === 'sent') { setState({ k: 'sent', r }); onDone?.(r) }
    else if (r.status === 'existing') setState({ k: 'existing', r })
    else setState({ k: 'err', msg: r.error || 'Falhou.', loc: r.status === 'needs_location' })
  }
  // o Órbita leva você à aba recém-aberta: o diálogo não pode ficar "preso" na tela do Brain
  useEffect(() => { if (state.k === 'sent' && app.screen !== 'obrain') onClose() }, [app.screen, state.k, onClose])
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
        {state.k === 'err' && <div className="st-msg err" role="alert" data-testid="ob-exec-err">{state.msg}</div>}
        {state.k === 'existing' && <div className="st-msg err" role="alert" data-testid="ob-exec-existing">Já existe uma execução de {code} ({state.r.run.state === 'sent' ? 'enviada' : state.r.run.state === 'opened' ? 'aberta' : 'preparada'}).
          <div className="ob-actions">
            <button className="confirm-btn" onClick={() => { exec.openTab(state.r.run.tab_key); onClose() }} data-testid="ob-exec-open-existing">Abrir a aba existente</button>
            <button className="confirm-btn" onClick={() => run(true)} data-testid="ob-exec-again">Iniciar nova tentativa</button></div></div>}
        {state.k === 'sent' && <div className="st-msg ok" role="status" data-testid="ob-exec-ok">Enviado para a aba <b>{code}</b>. Acompanhe a execução por lá.
          <div className="ob-actions"><button className="confirm-btn" onClick={() => { exec.openTab(state.r.tab_key); onClose() }} data-testid="ob-exec-goto">Abrir a aba {code}</button></div></div>}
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
        {status && <span className="ob-badge ob-muted">{PROMPT_STATUS_LABEL[status] || status}</span>}
      </div>
      <pre className={'ob-pcard-body' + (long && !open ? ' clamp' : '')} data-testid="ob-pcard-body">{text}</pre>
      <div className="ob-actions ob-pcard-actions">
        <button className="confirm-btn" onClick={async () => { await copyText(text); setCopied(true); setTimeout(() => setCopied(false), 1500) }} data-testid="ob-pcard-copy"><Icon name="copy" /> {copied ? 'Copiado' : 'Copiar'}</button>
        {long && <button className="confirm-btn" onClick={() => setOpen(o => !o)} aria-expanded={open} data-testid="ob-pcard-expand">{open ? 'Recolher' : `Expandir (${lines} linhas)`}</button>}
        {onEdit && <button className="confirm-btn" onClick={onEdit} data-testid="ob-pcard-edit">Editar</button>}
        {canExecute && <button className="confirm-btn ob-primary" onClick={() => setDlg(true)} data-testid="ob-pcard-exec"><Icon name="play" /> Executar no Claude Code</button>}
        {last?.tab_key && <button className="confirm-btn" onClick={() => exec.openTab(last.tab_key)} data-testid="ob-pcard-goto">Ir para a aba {code}</button>}
        {extra}
      </div>
      {dlg && <ExecuteDialog project={project} code={code} title={title} text={text} sourceMsg={sourceMsg} onClose={() => setDlg(false)} onDone={onChanged} />}
    </div>
  )
}

// Bloco ```orbita-prompt``` dentro de uma mensagem do Brain: lido como PROMPT (não como código comum), com quebra de linha.
// Só é "executável" depois de salvo como prompt numerado (código estável) e com clique explícito no diálogo de execução.
export const BrainPromptCtx = createContext(null)
// true enquanto a resposta do Brain ainda está chegando: um prompt incompleto NUNCA pode ser salvo/executado
export const StreamCtx = createContext(false)

export function PromptDraftBlock({ code }) {
  const ctx = useContext(BrainPromptCtx)
  const streaming = useContext(StreamCtx)
  const first = code.split('\n')[0].replace(/^\s*objetivo\s*:\s*/i, '').trim() || 'Prompt proposto pelo Brain'
  const [open, setOpen] = useState(false)
  const [copied, setCopied] = useState(false)
  const [saved, setSaved] = useState(null)
  const [dlg, setDlg] = useState(false)
  const [err, setErr] = useState('')
  const lines = code.split('\n').length
  const long = lines > COLLAPSED_LINES
  const go = async () => {
    setErr('')
    const s = saved || await ctx.save({ objective: first, body: code })
    if (!s?.code) { setErr(s?.error || 'Não foi possível salvar o prompt.'); return }
    setSaved(s)
    setDlg(true)
  }
  return (
    <div className="ob-pcard ob-pdraft" data-testid="ob-pdraft">
      <div className="ob-pcard-head"><span className="ob-pcard-id">{saved ? saved.code : 'Prompt'}</span><span className="ob-pcard-title ob-grow">{first}</span>
        <span className="ob-badge ob-muted">{streaming ? 'recebendo…' : saved ? 'salvo' : 'proposto'}</span></div>
      <pre className={'ob-pcard-body' + (long && !open ? ' clamp' : '')} data-testid="ob-pdraft-body">{code}</pre>
      {err && <div className="st-msg err" role="alert">{err}</div>}
      <div className="ob-actions ob-pcard-actions">
        <button className="confirm-btn" onClick={async () => { await copyText(code); setCopied(true); setTimeout(() => setCopied(false), 1500) }} data-testid="ob-pdraft-copy"><Icon name="copy" /> {copied ? 'Copiado' : 'Copiar'}</button>
        {long && <button className="confirm-btn" onClick={() => setOpen(o => !o)} aria-expanded={open}>{open ? 'Recolher' : `Expandir (${lines} linhas)`}</button>}
        {ctx && ctx.canExecute && <button className="confirm-btn ob-primary" onClick={go} disabled={streaming} title={streaming ? 'Aguarde o fim da resposta' : undefined} data-testid="ob-pdraft-exec"><Icon name="play" /> {streaming ? 'Aguarde o fim da resposta…' : saved ? 'Executar no Claude Code' : 'Salvar e executar…'}</button>}
      </div>
      {dlg && saved && <ExecuteDialog project={ctx.project} code={saved.code} title={first} text={code} onClose={() => setDlg(false)} />}
    </div>
  )
}
