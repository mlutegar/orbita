// Brain-P2 — importar prompt do Brain (colar / Markdown) -> escolher sessão -> revisar/editar -> confirmar.
// O texto entra só como RASCUNHO e nada é executado sem o clique em "Enviar para execução". Uma única execução.
import React, { useEffect, useMemo, useRef, useState } from 'react'
import Icon from '../Icon'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import { useUiActions } from '../../context/UiActionsContext'
import { openProject } from '../../utils/openProject'
import { normPath } from '../../utils/fileKinds'
import { brainAnalyze, brainConfirmImport, newImportId, readClipboardOnClick, fmtChars, insertDraft } from './brainApi'
import { brainActions, useBrainUi } from './brainStore'

const MAX_FILE = 5 * 1024 * 1024   // arquivo .md/.txt: 5 MB (bem acima de qualquer prompt realista)

export default function BrainImportModal({ b, onClose }) {
  const { state, dispatch } = useApp()
  const ui = useBrainUi()
  const { invoke } = useUiActions()
  // O projeto é fixado ao abrir: trocar de projeto durante a composição NÃO redireciona o prompt.
  const [proj] = useState(() => ui.draft?.projectPath || b.path)
  const [projName] = useState(() => (ui.draft?.projectPath === proj && ui.draft.projectName) || b.cfg?.project_name || '')
  const [text, setText] = useState(() => (ui.draft?.projectPath === proj ? ui.draft.text : ''))
  const [analysis, setAnalysis] = useState(null)
  const [target, setTarget] = useState(() => (ui.draft?.projectPath === proj && ui.draft.target) || 'current')
  const [newName, setNewName] = useState('')
  const [nameTouched, setNameTouched] = useState(false)
  const [ack, setAck] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState({ kind: '', text: '' })
  const sending = useRef(false)
  const importId = useRef(newImportId())
  const createdKey = useRef(null)
  const fileRef = useRef(null)
  const taRef = useRef(null)

  const sessions = useMemo(() => Object.values(state.tabs).filter(t => t.path && normPath(t.path).toLowerCase() === normPath(proj).toLowerCase()), [state.tabs, proj])
  const originKey = useRef(state.activeKey)
  const locked = normPath(b.path).toLowerCase() !== normPath(proj).toLowerCase()
  const sessionKey = target === 'current' ? (sessions.find(s => s.key === originKey.current)?.key || sessions[0]?.key || '') : target
  const targetTab = state.tabs[sessionKey]

  useEffect(() => { brainActions.setDraft({ projectPath: proj, projectName: projName, text, target, tabKey: originKey.current }) }, [proj, projName, text, target])
  useEffect(() => { taRef.current?.focus() }, [])
  // "Colar prompt" do painel: tenta ler a área de transferência UMA vez, logo após o clique que abriu o modal.
  useEffect(() => { if (ui.autoPaste) { brainActions.modal('import'); paste() } }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const h = (e) => e.key === 'Escape' && !busy && onClose(); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h) }, [onClose, busy])

  // Análise (tamanho, número do prompt, nome sugerido, avisos) — só leitura, no servidor, sem rede externa.
  useEffect(() => {
    if (!text.trim()) { setAnalysis(null); return }
    let alive = true
    const t = setTimeout(() => {
      brainAnalyze(proj, text).then(d => { if (alive && d.ok) { setAnalysis(d); setAck(false) } }).catch(() => {})
    }, 250)
    return () => { alive = false; clearTimeout(t) }
  }, [text, proj])
  useEffect(() => { if (analysis && !nameTouched) setNewName(analysis.suggested_name) }, [analysis, nameTouched])

  async function paste() {
    const r = await readClipboardOnClick()          // só dentro deste clique, nunca em segundo plano
    if (!r.ok) { setMsg({ kind: 'err', text: r.error }); return }
    if (!r.text.trim()) { setMsg({ kind: 'err', text: 'A área de transferência está vazia.' }); return }
    if (text.trim() && !(await invoke('confirm', { title: 'Substituir o texto?', message: 'O texto atual será trocado pelo conteúdo da área de transferência.', confirmLabel: 'Substituir' }))) return
    // Windows entrega a área de transferência com CRLF; o texto original do ChatGPT usa LF (arquivos .md/.txt não são alterados).
    setText(r.text.split(String.fromCharCode(13, 10)).join(String.fromCharCode(10))); setMsg({ kind: '', text: '' })
  }
  function onFile(e) {
    const f = e.target.files?.[0]; e.target.value = ''
    if (!f) return
    if (!/\.(md|markdown|txt)$/i.test(f.name)) { setMsg({ kind: 'err', text: 'Use um arquivo .md ou .txt.' }); return }
    if (f.size > MAX_FILE) { setMsg({ kind: 'err', text: 'Arquivo grande demais (máx. 5 MB).' }); return }
    const rd = new FileReader()
    rd.onload = () => { { const t = String(rd.result || ''); setText(t.charCodeAt(0) === 0xFEFF ? t.slice(1) : t) } setMsg({ kind: '', text: '' }) }
    rd.onerror = () => setMsg({ kind: 'err', text: 'Não consegui ler o arquivo.' })
    rd.readAsText(f, 'utf-8')
  }

  const needAck = !!analysis?.sensitive?.length
  const canDraft = !busy && !locked && !!text.trim() && !!analysis && (target === 'new' ? !!newName.trim() : !!sessionKey)
  const canSend = !busy && !locked && !!text.trim() && !!analysis && (!needAck || ack) && (target === 'new' ? !!newName.trim() : !!sessionKey)

  async function confirm() {
    if (sending.current || !canSend) return           // trava síncrona: duplo clique não gera 2ª execução
    sending.current = true; setBusy(true); setMsg({ kind: '', text: '' })
    try {
      let key = sessionKey
      if (target === 'new') {
        key = createdKey.current
        if (!key) {
          key = await openProject(dispatch, { path: proj, label: newName.trim(), request_id: importId.current })
          if (!key || key === true) { setMsg({ kind: 'err', text: 'Não consegui abrir a nova sessão. Nada foi enviado.' }); return }
          createdKey.current = key
        }
      }
      const c = await brainConfirmImport({ path: proj, key, text, import_id: importId.current, prompt_id: analysis.prompt_id, new_session: target === 'new' })
      if (!c.ok) { setMsg({ kind: 'err', text: c.error || 'O Órbita recusou a importação. Nada foi enviado.' }); return }
      if (!c.first) { setMsg({ kind: 'ok', text: 'Este prompt já foi enviado (confirmação duplicada ignorada).' }); return }
      let r
      try { r = await api('/api/send', { key, text }, { noRetry: true, timeout: 60000 }) } catch { r = null }
      if (!r || !r.ok) {
        importId.current = newImportId()               // permite tentar de novo (nada chegou ao agente)
        setMsg({ kind: 'err', text: 'Falha ao enviar para a sessão. O rascunho foi mantido; tente de novo.' }); return
      }
      brainActions.setDraft(null)
      dispatch({ type: 'SWITCH_TAB', key })
      dispatch({ type: 'SET_FLASH', flash: { text: `Prompt enviado (${fmtChars(analysis.chars)} caracteres, 1 execução)`, kind: 'ok' } })
      onClose()
    } finally { sending.current = false; setBusy(false) }
  }

  // Caminho principal: o prompt vira RASCUNHO na caixa da sessão (nada executa). Você revisa lá e envia com o botão normal.
  async function toDraft() {
    if (sending.current || !canDraft) return
    sending.current = true; setBusy(true); setMsg({ kind: '', text: '' })
    try {
      let key = sessionKey
      if (target === 'new') {
        key = createdKey.current
        if (!key) {
          key = await openProject(dispatch, { path: proj, label: newName.trim(), request_id: importId.current })
          if (!key || key === true) { setMsg({ kind: 'err', text: 'Não consegui abrir a nova sessão. Nada foi inserido.' }); return }
          createdKey.current = key
        }
      }
      const c = await brainConfirmImport({ path: proj, key, text, import_id: importId.current, prompt_id: analysis.prompt_id, new_session: target === 'new', as_draft: true })
      if (!c.ok) { setMsg({ kind: 'err', text: c.error || 'O Órbita recusou a importação. Nada foi inserido.' }); return }
      if (!c.first) { setMsg({ kind: 'ok', text: 'Este prompt já foi inserido como rascunho.' }); return }
      insertDraft(key, text)
      brainActions.setDraft(null)
      dispatch({ type: 'SWITCH_TAB', key })
      dispatch({ type: 'SET_FLASH', flash: { text: `Prompt inserido como rascunho (${fmtChars(analysis.chars)} caracteres). Revise e envie.`, kind: 'ok', duration: 6000 } })
      onClose()
    } finally { sending.current = false; setBusy(false) }
  }

  const backToProject = () => { const k = ui.draft?.tabKey || originKey.current; if (k && state.tabs[k]) dispatch({ type: 'SWITCH_TAB', key: k }) }

  return (
    <div className="modal-overlay brain-overlay" data-testid="brain-import-modal">
      <div className="modal-sheet brain-modal brain-modal--wide" role="dialog" aria-label="Importar prompt do Brain">
        <div className="modal-header">
          <span className="modal-title"><Icon name="download" /> Importar prompt do Brain — {projName || 'projeto'}</span>
          <button className="modal-close-btn" onClick={() => !busy && onClose()} aria-label="Fechar"><Icon name="x" /></button>
        </div>
        <div className="brain-form">
          {locked && (
            <div className="brain-warn" role="alert" data-testid="brain-locked">
              O projeto ativo mudou. Este rascunho pertence a <strong>{projName || 'outro projeto'}</strong> e o envio está bloqueado.
              {' '}<button className="brain-linkbtn" onClick={backToProject}>Voltar ao projeto</button>
            </div>
          )}
          <div className="brain-row">
            <button className="brain-btn" onClick={paste} data-testid="brain-paste"><Icon name="copy" /> Colar da área de transferência</button>
            <button className="brain-btn" onClick={() => fileRef.current?.click()} data-testid="brain-md"><Icon name="file" /> Importar Markdown</button>
            <input ref={fileRef} type="file" accept=".md,.markdown,.txt,text/markdown,text/plain" hidden onChange={onFile} data-testid="brain-file" />
          </div>
          <textarea ref={taRef} className="brain-ta" value={text} onChange={e => setText(e.target.value)} spellCheck={false}
            placeholder="Cole aqui o prompt gerado pelo Brain (Ctrl+V). O conteúdo completo aparece aqui e pode ser editado antes de enviar."
            data-testid="brain-text" aria-label="Conteúdo do prompt" />
          <div className="brain-meta" data-testid="brain-meta">
            {analysis ? (
              <>
                <span><strong>{fmtChars(analysis.chars)}</strong> caracteres · {fmtChars(analysis.lines)} linhas{analysis.code_blocks ? ` · ${analysis.code_blocks} bloco(s) de código` : ''}</span>
                {analysis.prompt_id && <span className="brain-chip" data-testid="brain-pid">{analysis.prompt_id}</span>}
              </>
            ) : <span>{text.trim() ? 'Analisando…' : 'Nenhum conteúdo ainda.'}</span>}
          </div>
          <div className="brain-hint">Nada é truncado nem dividido: o prompt vai inteiro, em uma única execução. O limite real é a janela de contexto do modelo.</div>
          {needAck && (
            <label className="brain-warn" data-testid="brain-sensitive">
              <input type="checkbox" checked={ack} onChange={e => setAck(e.target.checked)} />{' '}
              Possível conteúdo sensível detectado: {analysis.sensitive.join(', ')}. Revisei e quero enviar assim mesmo.
            </label>
          )}
          <fieldset className="brain-target">
            <legend>Enviar para</legend>
            <label><input type="radio" name="bt" checked={target === 'current'} onChange={() => setTarget('current')} disabled={!sessions.length} data-testid="brain-target-current" />
              {' '}Sessão atual{targetTab ? `: ${targetTab.name || 'sem nome'}` : ''}{targetTab?.busy ? ' (ocupada — o envio entra na fila dela)' : ''}</label>
            {sessions.length > 1 && (
              <label><input type="radio" name="bt" checked={target !== 'current' && target !== 'new'} onChange={() => setTarget(sessions.find(s => s.key !== sessionKey)?.key || sessions[0].key)} />
                {' '}Outra sessão deste projeto:{' '}
                <select value={target !== 'current' && target !== 'new' ? target : ''} onChange={e => setTarget(e.target.value)} data-testid="brain-target-select">
                  <option value="" disabled>escolher…</option>
                  {sessions.map(s => <option key={s.key} value={s.key}>{s.name || s.key.split('::').pop()}</option>)}
                </select></label>
            )}
            <label><input type="radio" name="bt" checked={target === 'new'} onChange={() => setTarget('new')} data-testid="brain-target-new" /> Nova sessão neste projeto</label>
            {target === 'new' && (
              <input className="brain-newname" value={newName} onChange={e => { setNewName(e.target.value); setNameTouched(true) }} maxLength={80}
                aria-label="Nome da nova aba" placeholder="Nome da aba" data-testid="brain-newname" />
            )}
          </fieldset>
          {msg.text && <div className={msg.kind === 'err' ? 'brain-warn' : 'brain-ok'} role="status" data-testid="brain-msg">{msg.text}</div>}
          <div className="brain-actions">
            <button className="brain-btn brain-btn--primary" onClick={toDraft} disabled={!canDraft} data-testid="brain-draft">
              <Icon name="note" /> {busy ? 'Inserindo…' : 'Inserir como rascunho na sessão'}
            </button>
            <button className="brain-btn" onClick={confirm} disabled={!canSend} data-testid="brain-send">
              <Icon name="send" /> {busy ? 'Enviando…' : `Enviar para execução agora${analysis ? ` (${fmtChars(analysis.chars)} car., 1 execução)` : ''}`}
            </button>
            <button className="brain-btn brain-btn--ghost" onClick={() => { setText(''); brainActions.setDraft(null) }} disabled={busy || !text} data-testid="brain-clear">Limpar rascunho</button>
            <button className="brain-btn brain-btn--ghost" onClick={() => !busy && onClose()}>Fechar (mantém o rascunho)</button>
          </div>
        </div>
      </div>
    </div>
  )
}
