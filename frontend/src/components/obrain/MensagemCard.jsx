// P10.1.27/P10.1.27.3 — cartão de mensagem sugerida pelo Brain (bloco ```orbita-mensagem```) e ação manual "Salvar como mensagem".
// O servidor registra a sugestão em MENSAGENS.md ("pendente de envio"); o cartão só confirma o registro DEPOIS de consultar o que foi persistido
// e oferece copiar, editar, abrir na central e marcar como enviada (ação explícita). Copiar NÃO marca como enviada e o Órbita nunca envia nada.
import React, { useContext, useEffect, useState } from 'react'
import Icon from '../Icon'
import { copyText, oPost } from './obrainApi'
import { obrainSet } from './obrainStore'
import { BrainPromptCtx, StreamCtx } from './PromptCard'

// Mesma leitura do servidor (messages.extract_drafts): formato canônico ou, fora dele, só as primeiras linhas reconhecidas viram campos.
const HEAD = /^\s*\**\s*(para|destinat[áa]rio|canal|assunto)\s*\**\s*:\s*(.*)$/i
const header = (ln) => { const m = HEAD.exec(ln); if (!m) return null; const k = m[1].toLowerCase(); return [k.startsWith('destinat') ? 'para' : k, (ln.trim().startsWith('*') ? m[2].trim().replace(/^\*+|\*+$/g, '') : m[2]).trim()] }

export function parseMensagem(code) {
  const lines = String(code || '').replace(/\r\n/g, '\n').split('\n')
  const sep = lines.findIndex(l => /^-{3,}$/.test(l.trim()))
  const head = lines.slice(0, Math.max(sep, 0)).filter(l => l.trim()).map(header)
  let f = {}, i = 0
  if (sep >= 0 && head.every(Boolean) && new Set(head.map(h => h[0])).size === head.length) { f = Object.fromEntries(head); i = sep + 1 }
  else {
    for (; i < lines.length; i++) {
      if (!lines[i].trim()) continue
      const h = header(lines[i])
      if (!h || h[0] in f) break
      f[h[0]] = h[1]
    }
  }
  return { to: f.para || '', channel: f.canal || '', subject: f.assunto || '', body: lines.slice(i).join('\n').replace(/^\n+/, '').trimEnd() }
}

const ST = { rascunho: 'rascunho', pendente: 'pendente de envio', enviada: 'enviada', aguardando: 'aguardando resposta', respondida: 'respondida', encerrada: 'encerrada', cancelada: 'cancelada', arquivada: 'encerrada' }
export const ROLES = [['', 'Papel (opcional)'], ['cliente', 'Cliente'], ['sócio', 'Sócio'], ['colaborador', 'Colaborador'], ['outro', 'Outro']]

function EditForm({ init, busy, onSave, onCancel, saveLabel = 'Salvar' }) {
  const [f, setF] = useState(init)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  return (
    <div className="ob-mform" data-testid="ob-mc-form">
      <div className="ob-mgrid">
        <input className="txt" placeholder="Destinatário" value={f.to} onChange={set('to')} aria-label="Destinatário" data-testid="ob-mc-to" />
        <input className="txt" placeholder="Canal (WhatsApp, e-mail…)" value={f.channel} onChange={set('channel')} aria-label="Canal" data-testid="ob-mc-channel" />
        <select className="txt" value={f.role || ''} onChange={set('role')} aria-label="Papel do destinatário" data-testid="ob-mc-role">{ROLES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        <input className="txt ob-mwide" placeholder="Assunto" value={f.subject} onChange={set('subject')} aria-label="Assunto" data-testid="ob-mc-subject" />
      </div>
      <textarea className="txt" rows={6} value={f.body} onChange={set('body')} aria-label="Texto" data-testid="ob-mc-body" />
      <div className="ob-actions"><button className="confirm-btn ob-primary" disabled={busy || !f.body.trim() || !f.to.trim() || !f.subject.trim()} onClick={() => onSave(f)} data-testid="ob-mc-save">{saveLabel}</button>
        <button className="confirm-btn" onClick={onCancel}>Cancelar</button></div>
    </div>
  )
}

export function MensagemBlock({ code }) {
  const ctx = useContext(BrainPromptCtx)
  const streaming = useContext(StreamCtx)
  const project = ctx?.project
  const m = parseMensagem(code)
  const [reg, setReg] = useState(null)             // mensagem persistida (public) | null
  const [exact, setExact] = useState(true)
  const [phase, setPhase] = useState('loading')    // loading | ok | missing
  const [mode, setMode] = useState('')             // '' | edit | sent
  const [copied, setCopied] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const valid = !!m.body

  const lookup = async () => {
    const r = await oPost('mensagens/lookup', { project, to: m.to, subject: m.subject, body: m.body })
    if (r.ok && r.found) { setReg(r.message); setExact(!!r.exact); setPhase('ok') } else setPhase('missing')
  }
  useEffect(() => { if (valid && !streaming && project) lookup() }, [streaming, project, code])   // eslint-disable-line react-hooks/exhaustive-deps
  if (!valid) return <pre className="ob-pcard-body">{code}</pre>

  const act = async (path, body) => {
    setBusy(true); setErr('')
    const r = await oPost(`mensagens/${path}`, { project, id: reg?.id, rev: reg?.rev, ...body })
    setBusy(false)
    if (!r.ok) { setErr(r.code === 'conflict' ? 'A mensagem mudou na central; atualizei o cartão. Tente de novo.' : (r.error || 'Falhou.')); await lookup(); return false }
    if (r.message) setReg(r.message)
    setMode(''); return true
  }
  const retry = async () => {
    setBusy(true); setErr('')
    const r = await oPost('mensagens/create', { project, to: m.to, channel: m.channel, subject: m.subject, body: m.body, origin: 'brain', status: 'pendente', dedupe: true })
    setBusy(false)
    if (r.ok && r.message) { setReg(r.message); setExact(true); setPhase('ok') } else setErr(r.error || 'Não foi possível salvar. Tente de novo.')
  }
  const text = reg ? (reg.sent || reg.suggested) : m.body
  const sentDone = !!reg?.sent_at
  const title = `${reg?.subject || m.subject || 'Mensagem sugerida'} · para ${reg?.to || m.to || '(destinatário a definir)'}${(reg?.channel || m.channel) ? ` (${reg?.channel || m.channel})` : ''}`
  return (
    <div className="ob-pcard ob-mcard" data-testid="ob-mcard" data-phase={phase}>
      <div className="ob-pcard-head">
        <span className="ob-pcard-id">✉</span>
        <span className="ob-pcard-title ob-grow">{title}</span>
        <span className="ob-badge ob-muted" data-testid="ob-mcard-status">{phase === 'ok' ? `${reg.id} · ${ST[reg.status] || reg.status}` : phase === 'missing' ? 'não registrada' : 'sugestão'}</span>
      </div>
      {mode === 'edit' ? <EditForm init={{ to: reg.to, channel: reg.channel, role: reg.role || '', subject: reg.subject, body: reg.suggested }} busy={busy} onCancel={() => setMode('')}
        onSave={(f) => act('update', { to: f.to, channel: f.channel, role: f.role || '', subject: f.subject, body: f.body })} />
        : <pre className="ob-pcard-body">{text}</pre>}
      {phase === 'ok' && <div className="st-row-desc" data-testid="ob-mcard-reg">{exact ? 'Registrada na central de Mensagens' : 'Existe uma versão mais recente desta mensagem na central'}{sentDone ? ' · marcada como enviada' : ' · ainda não enviada'}{reg.copied_at && !sentDone ? ' · copiada (não enviada)' : ''}</div>}
      {phase === 'missing' && !streaming && <div className="st-msg err" data-testid="ob-mcard-miss">Não consegui registrar esta sugestão na central. <button className="ob-link" onClick={retry} disabled={busy} data-testid="ob-mcard-retry">Tentar salvar de novo</button></div>}
      {err && <div className="st-msg err" role="alert" data-testid="ob-mcard-err">{err}</div>}
      {mode === 'sent' && <div className="ob-actions"><span className="st-row-desc">Confirma que você já enviou esta mensagem por fora?</span>
        <button className="confirm-btn ob-primary" disabled={busy} onClick={() => act('action', { action: 'sent' })} data-testid="ob-mcard-sent-ok">Sim, marcar como enviada</button>
        <button className="confirm-btn" onClick={() => setMode('')}>Cancelar</button></div>}
      <div className="ob-actions">
        <button className="ob-ico" onClick={async () => { await copyText(text); setCopied(true); setTimeout(() => setCopied(false), 1500); if (reg && !sentDone) act('action', { action: 'copied' }) }} title="Copiar (não marca como enviada)" aria-label="Copiar mensagem" data-testid="ob-mcard-copy"><Icon name="copy" size={14} />{copied && <span className="ob-ico-t">Copiado</span>}</button>
        {phase === 'ok' && !sentDone && !['encerrada', 'cancelada', 'arquivada'].includes(reg.status) && <button className="ob-link" onClick={() => setMode('edit')} data-testid="ob-mcard-edit">editar</button>}
        {phase === 'ok' && !sentDone && !['encerrada', 'cancelada', 'arquivada'].includes(reg.status) && <button className="ob-link" onClick={() => setMode('sent')} data-testid="ob-mcard-sent">marcar como enviada</button>}
        <button className="ob-link" onClick={() => obrainSet({ tab: 'mensagens' })} data-testid="ob-mcard-open">abrir em Mensagens</button>
      </div>
    </div>
  )
}

// Ação manual para texto comum (blocos ```text``` e respostas inteiras, inclusive antigas): prévia editável, projeto atual, sem classificar nada sozinha.
export function SaveAsMessage({ text, project: projectProp, label = 'Salvar como mensagem', msgId = '', convId = '', className = 'ob-link', ariaLabel }) {
  const ctx = useContext(BrainPromptCtx)
  const project = projectProp || ctx?.project
  const [open, setOpen] = useState(false)
  const [done, setDone] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [sel, setSel] = useState('')
  if (!project || !String(text || '').trim()) return null
  const save = async (f) => {
    setBusy(true); setErr('')
    const r = await oPost('mensagens/create', { project, to: f.to, channel: f.channel, subject: f.subject, body: f.body, origin: 'manual', status: 'pendente', dedupe: true, role: f.role || '', source: msgId ? `msg:${msgId}` : '', conversation: convId || '' })
    setBusy(false)
    if (r.ok && r.message) { setDone(r.message); setOpen(false) } else setErr(r.error || 'Não foi possível salvar. Tente de novo.')
  }
  return (
    <span className="ob-savemsg" data-testid="ob-savemsg">
      {done ? <span className="st-row-desc" data-testid="ob-savemsg-ok">Salva como {done.id} · <button className="ob-link" onClick={() => obrainSet({ tab: 'mensagens' })}>abrir em Mensagens</button></span>
        : <button className={className} aria-label={ariaLabel} onMouseDown={() => { try { setSel(String(window.getSelection?.()?.toString() || '').trim()) } catch { setSel('') } }}
          onClick={() => setOpen(o => !o)} title="Registra esta resposta (ou o trecho que você selecionou) como mensagem para acompanhar" data-testid="ob-savemsg-btn">{label}</button>}
      {open && <EditForm init={{ to: '', channel: '', role: '', subject: '', body: String(sel && String(text).includes(sel) ? sel : text).trim().slice(0, 20000) }} busy={busy} onCancel={() => setOpen(false)} onSave={save} />}
      {err && <div className="st-msg err" role="alert">{err}</div>}
    </span>
  )
}
