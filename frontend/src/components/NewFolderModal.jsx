import React, { useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { suggestFolderName, gitUrlProblem } from '../utils/gitUrl'

/**
 * "Nova pasta": pasta vazia (como antes) ou clonar de um repositório git.
 * onDone({ path, openTab }) é chamado quando a pasta existe; o pai atualiza a lista e abre a aba se pedido.
 */
export default function NewFolderModal({ parent, onClose, onDone }) {
  const [mode, setMode] = useState('empty')            // 'empty' | 'clone'
  const [name, setName] = useState('')
  const [nameEdited, setNameEdited] = useState(false)
  const [url, setUrl] = useState('')
  const [branch, setBranch] = useState('')
  const [openTab, setOpenTab] = useState(true)
  const [busy, setBusy] = useState(false)
  const [progress, setProgress] = useState(null)       // { percent, phase }
  const [error, setError] = useState('')
  const alive = useRef(true)
  useEffect(() => () => { alive.current = false }, [])

  const urlProblem = mode === 'clone' ? gitUrlProblem(url) : ''
  const canSubmit = !busy && name.trim() && (mode === 'empty' || (url.trim() && !urlProblem))

  function onUrl(v) {
    setUrl(v)
    if (!nameEdited) setName(suggestFolderName(v))
  }

  async function post(path, body) {
    let r
    try { r = await api(path, body, { noRetry: true }) } catch {
      throw new Error('Não consegui falar com o Órbita. Confira se ele está aberto no computador.')
    }
    const d = await r.json().catch(() => null)
    if (!r.ok || !d || !d.ok) {
      const byStatus = r.status === 401 || r.status === 403 ? 'Sessão expirada ou sem permissão. Entre de novo no Órbita.'
        : r.status === 404 ? 'O Órbita aberto no computador é uma versão antiga e não sabe fazer isso. Atualize o app.'
        : 'O Órbita respondeu com erro (' + r.status + ').'
      throw new Error((d && d.error) || byStatus)
    }
    return d
  }

  async function submit() {
    if (!canSubmit) return
    setBusy(true); setError(''); setProgress(null)
    try {
      if (mode === 'empty') {
        const d = await post('/api/create_folder', { parent_path: parent, name: name.trim() })
        onDone({ path: d.path, openTab: false, created: true, warning: d.warning })
        return
      }
      const d = await post('/api/clone', { parent_path: parent, name: name.trim(), url: url.trim(), branch: branch.trim() })
      setProgress({ percent: 0, phase: 'Iniciando' })
      for (;;) {
        await new Promise(r => setTimeout(r, 700))
        if (!alive.current) return
        let s
        try {
          const r = await apiFetch('/api/clone/status?id=' + encodeURIComponent(d.id))
          s = await r.json()
        } catch { continue }          // falha de rede passageira: tenta de novo
        if (!s || !s.ok) throw new Error((s && s.error) || 'Perdi o acompanhamento do clone.')
        setProgress({ percent: s.percent, phase: s.phase })
        if (s.status === 'error') throw new Error(s.error || 'O clone falhou.')
        if (s.status === 'done') { onDone({ path: s.path, openTab, cloned: true, warning: d.warning }); return }
      }
    } catch (e) {
      if (alive.current) { setError(e.message); setBusy(false); setProgress(null) }
    }
  }

  return (
    <div className="modal-overlay confirm-overlay" onClick={() => { if (!busy) onClose() }}>
      <div className="confirm-box nf-box" role="dialog" aria-modal="true" aria-label="Nova pasta" data-testid="new-folder"
        onClick={e => e.stopPropagation()}>
        <div className="confirm-title">Nova pasta</div>
        <div className="confirm-msg">Criar em:{'\n'}{parent}</div>

        <div className="nf-seg" role="tablist">
          {[['empty', 'Pasta vazia'], ['clone', 'Clonar do Git']].map(([v, label]) => (
            <button key={v} role="tab" aria-selected={mode === v} data-testid={'nf-mode-' + v} disabled={busy}
              className={'nf-seg-btn' + (mode === v ? ' on' : '')} onClick={() => { setMode(v); setError('') }}>{label}</button>
          ))}
        </div>

        {mode === 'clone' && (
          <>
            <label className="nf-label" htmlFor="nf-url">URL do repositório</label>
            <input id="nf-url" data-testid="nf-url" className="confirm-input" type="text" autoFocus disabled={busy}
              placeholder="https://github.com/dono/repo.git ou git@github.com:dono/repo.git"
              value={url} onChange={e => onUrl(e.target.value)} autoCapitalize="none" autoCorrect="off" spellCheck={false} />
            {urlProblem && <div className="nf-err" data-testid="nf-url-problem">{urlProblem}</div>}
          </>
        )}

        <label className="nf-label" htmlFor="nf-name">Nome da pasta</label>
        <input id="nf-name" data-testid="nf-name" className="confirm-input" type="text" disabled={busy}
          autoFocus={mode === 'empty'} placeholder="Nome da pasta" value={name}
          onChange={e => { setName(e.target.value); setNameEdited(true) }}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); submit() } }} />

        {mode === 'clone' && (
          <>
            <label className="nf-label" htmlFor="nf-branch">Branch (opcional)</label>
            <input id="nf-branch" data-testid="nf-branch" className="confirm-input" type="text" disabled={busy}
              placeholder="padrão do repositório" value={branch} onChange={e => setBranch(e.target.value)}
              autoCapitalize="none" autoCorrect="off" spellCheck={false} />
            <label className="nf-check">
              <input type="checkbox" data-testid="nf-open-tab" checked={openTab} disabled={busy} onChange={e => setOpenTab(e.target.checked)} />
              <span>Abrir uma aba nesta pasta ao terminar</span>
            </label>
            <div className="nf-hint">Repositório privado usa o login do GitHub ou a chave SSH configurados no servidor (P60).</div>
          </>
        )}

        {progress && (
          <div className="nf-progress" data-testid="nf-progress" role="status">
            <div className="nf-progress-txt">{progress.phase}… {progress.percent}%</div>
            <div className="nf-bar"><div className="nf-bar-fill" style={{ width: progress.percent + '%' }} /></div>
          </div>
        )}
        {error && <div className="nf-err" role="alert" data-testid="nf-error">{error}</div>}

        <div className="confirm-actions">
          <button className="confirm-btn confirm-btn--cancel" onClick={onClose} disabled={busy}>Cancelar</button>
          <button className="confirm-btn confirm-btn--primary" data-testid="nf-submit" onClick={submit} disabled={!canSubmit}>
            {busy ? (mode === 'clone' ? 'Clonando…' : 'Criando…') : (mode === 'clone' ? 'Clonar' : 'Criar')}
          </button>
        </div>
      </div>
    </div>
  )
}
