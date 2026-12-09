// Brain-P2 — "Copiar relatório para Brain": escolhe o trecho, revisa/edita, copia e abre a conversa associada.
// O ChatGPT não oferece API para escrever numa conversa existente: a colagem final é manual (Ctrl+V), por ação do usuário.
import React, { useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { useApp } from '../../context/AppContext'
import { normPath } from '../../utils/fileKinds'
import { brainReport, brainReportSent, copyText, openBrain, fmtChars } from './brainApi'
import { useBrainUi } from './brainStore'

const MODES = [
  ['last', 'Última resposta completa'],
  ['final', 'Relatório final da execução'],
  ['history', 'Trecho do histórico'],
  ['selection', 'Resposta selecionada'],
  ['custom', 'Resumo escrito por mim'],
]

export default function BrainReportModal({ b, onClose }) {
  const { state } = useApp()
  const ui = useBrainUi()
  const [proj] = useState(b.path)
  const [key] = useState(b.tabKey)
  const [mode, setMode] = useState('last')
  const [n, setN] = useState(3)
  const [text, setText] = useState('')
  const [sens, setSens] = useState([])
  const [ack, setAck] = useState(false)
  const [loading, setLoading] = useState(false)
  const [msg, setMsg] = useState({ kind: '', text: '' })
  const taRef = useRef(null)
  const seq = useRef(0)
  const cfg = b.cfg
  const locked = normPath(b.path).toLowerCase() !== normPath(proj).toLowerCase()
  const tab = state.tabs[key]

  useEffect(() => { const h = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h) }, [onClose])

  useEffect(() => {
    const id = ++seq.current
    setAck(false); setMsg({ kind: '', text: '' })
    if (mode === 'custom') { setText(''); setSens([]); return }
    if (mode === 'selection') {
      const s = ui.selection || ''
      setText(s); setSens([])
      if (!s) setMsg({ kind: 'err', text: 'Nenhum texto estava selecionado. Selecione o trecho no chat, abra o Brain de novo e escolha esta opção.' })
      return
    }
    if (!key) return
    setLoading(true)
    brainReport(key, mode, n).then(d => {
      if (id !== seq.current) return
      if (!d.ok) { setText(''); setMsg({ kind: 'err', text: d.error || 'Não consegui montar o relatório.' }); return }
      setText(d.text); setSens(d.sensitive || [])
      if (!d.text) setMsg({ kind: 'err', text: 'Esta sessão ainda não tem resposta do assistente.' })
    }).catch(() => id === seq.current && setMsg({ kind: 'err', text: 'Sem resposta do Órbita.' })).finally(() => id === seq.current && setLoading(false))
  }, [mode, n, key, ui.selection])

  const needAck = sens.length > 0
  const ready = !!text.trim() && !locked && (!needAck || ack)

  async function copyAndOpen(open) {
    if (!ready) return
    // Mesmo gesto do clique: a cópia é INICIADA antes de abrir a conversa (Safari/celular exigem ação do usuário em ambos).
    const copying = copyText(text)
    if (open && cfg?.url) openBrain(cfg.url, cfg.open_pref, 'rep')
    const ok = await copying
    if (!ok) { taRef.current?.focus(); taRef.current?.select(); setMsg({ kind: 'err', text: 'O navegador não deixou copiar. O texto está selecionado: use Ctrl+C / Cmd+C.' }); return }
    brainReportSent({ key, mode, text }).catch(() => {})
    setMsg({ kind: 'ok', text: `${fmtChars(text.length)} caracteres copiados. ${open ? 'Cole (Ctrl+V / Cmd+V) na conversa do Brain.' : ''}`, link: open && cfg?.url ? cfg.url : '' })
  }

  return (
    <div className="modal-overlay brain-overlay" data-testid="brain-report-modal">
      <div className="modal-sheet brain-modal brain-modal--wide" role="dialog" aria-label="Copiar relatório para o Brain">
        <div className="modal-header">
          <span className="modal-title"><Icon name="upload" /> Relatório para o Brain — {tab?.name || cfg?.project_name || ''}</span>
          <button className="modal-close-btn" onClick={onClose} aria-label="Fechar"><Icon name="x" /></button>
        </div>
        <div className="brain-form">
          {locked && <div className="brain-warn" role="alert" data-testid="brain-locked">O projeto ativo mudou: volte ao projeto desta sessão para copiar o relatório.</div>}
          <div className="brain-hint">Só entra o que você escolher aqui: logs de ferramentas, erros e arquivos de ambiente ficam de fora.</div>
          <label className="brain-lbl">O que enviar
            <select value={mode} onChange={e => setMode(e.target.value)} data-testid="brain-report-mode">
              {MODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          {mode === 'history' && (
            <label className="brain-lbl">Últimas respostas: {n}
              <input type="range" min={1} max={20} value={n} onChange={e => setN(Number(e.target.value))} data-testid="brain-report-n" />
            </label>
          )}
          <textarea ref={taRef} className="brain-ta" value={text} onChange={e => setText(e.target.value)} spellCheck={false}
            readOnly={loading} placeholder={mode === 'custom' ? 'Escreva o resumo que o Brain deve receber…' : loading ? 'Carregando…' : ''}
            data-testid="brain-report-text" aria-label="Conteúdo do relatório" />
          <div className="brain-meta"><span><strong>{fmtChars(text.length)}</strong> caracteres — conteúdo completo, sem truncar</span></div>
          {needAck && (
            <label className="brain-warn" data-testid="brain-sensitive">
              <input type="checkbox" checked={ack} onChange={e => setAck(e.target.checked)} />{' '}
              Possível conteúdo sensível: {sens.join(', ')}. Revisei e quero copiar assim mesmo.
            </label>
          )}
          {msg.text && (
            <div className={msg.kind === 'err' ? 'brain-warn' : 'brain-ok'} role="status" data-testid="brain-msg">
              {msg.text}
              {msg.link && <> A conversa não abriu? O navegador pode ter bloqueado o pop-up — <a href={msg.link} target="_blank" rel="noopener noreferrer" data-testid="brain-fallback-link">abrir a conversa do Brain</a>.</>}
            </div>
          )}
          <div className="brain-actions">
            <button className="brain-btn brain-btn--primary" onClick={() => copyAndOpen(true)} disabled={!ready || !cfg?.url} data-testid="brain-copy-open">
              <Icon name="external" /> Copiar e abrir Brain
            </button>
            <button className="brain-btn" onClick={() => copyAndOpen(false)} disabled={!ready} data-testid="brain-copy"><Icon name="copy" /> Só copiar</button>
            <button className="brain-btn brain-btn--ghost" onClick={onClose}>Fechar</button>
          </div>
        </div>
      </div>
    </div>
  )
}
