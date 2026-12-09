// Brain-P2 — seção "Brain Connect" das configurações do projeto.
import React, { useEffect, useState } from 'react'
import Icon from '../Icon'
import { useUiActions } from '../../context/UiActionsContext'
import { brainSave, brainRemove, quickCheckUrl, openBrain } from './brainApi'

export default function BrainSettings({ b, onClose }) {
  const { invoke } = useUiActions()
  const cfg = b.cfg
  const [enabled, setEnabled] = useState(!!cfg?.enabled)
  const [name, setName] = useState(cfg?.name || '')
  const [url, setUrl] = useState(cfg?.url || '')
  const [pref, setPref] = useState(cfg?.open_pref || 'window')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState({ kind: '', text: '' })
  const projectAtOpen = b.path
  const stale = projectAtOpen !== b.path

  useEffect(() => { const h = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h) }, [onClose])

  const urlErr = quickCheckUrl(url)
  const changed = (cfg?.url || '') !== url.trim()

  async function save() {
    if (busy) return
    setBusy(true); setMsg({ kind: '', text: '' })
    const d = await brainSave({ path: projectAtOpen, enabled, name, url: url.trim(), open_pref: pref }).catch(() => ({ ok: false, error: 'Sem resposta do Órbita.' }))
    setBusy(false)
    if (!d.ok) { setMsg({ kind: 'err', text: d.error || 'Não foi possível salvar.' }); return }
    b.setCfg(d); setMsg({ kind: 'ok', text: 'Associação salva.' })
    window.dispatchEvent(new Event('orbita-brain-changed'))
  }
  async function remove() {
    const ok = await invoke('confirm', { title: 'Remover associação?', message: 'A conversa do ChatGPT continua existindo; o Órbita só esquece o link deste projeto.', danger: true, confirmLabel: 'Remover' })
    if (!ok) return
    const d = await brainRemove(projectAtOpen).catch(() => ({ ok: false }))
    if (!d.ok) { setMsg({ kind: 'err', text: d.error || 'Falha ao remover.' }); return }
    b.setCfg(d); setUrl(''); setName(''); setEnabled(false); setMsg({ kind: 'ok', text: 'Associação removida.' })
    window.dispatchEvent(new Event('orbita-brain-changed'))
  }

  return (
    <div className="modal-overlay brain-overlay" onClick={onClose} data-testid="brain-settings-modal">
      <div className="modal-sheet brain-modal" onClick={e => e.stopPropagation()} role="dialog" aria-label="Brain Connect">
        <div className="modal-header">
          <span className="modal-title"><Icon name="brain" /> Brain Connect — {cfg?.project_name || 'Projeto'}</span>
          <button className="modal-close-btn" onClick={onClose} aria-label="Fechar"><Icon name="x" /></button>
        </div>
        <div className="brain-form">
          {stale && <div className="brain-warn" role="alert">O projeto ativo mudou. Volte ao projeto para editar este Brain.</div>}
          <label className="brain-check"><input type="checkbox" checked={enabled} onChange={e => setEnabled(e.target.checked)} data-testid="brain-enabled" /> Brain habilitado neste projeto</label>
          <label className="brain-lbl">Nome do Brain
            <input value={name} maxLength={60} onChange={e => setName(e.target.value)} placeholder={`${cfg?.project_name || 'Projeto'} Brain`} data-testid="brain-name" />
          </label>
          <label className="brain-lbl">URL da conversa no ChatGPT
            <input value={url} onChange={e => setUrl(e.target.value)} placeholder="https://chatgpt.com/g/…/c/…" spellCheck={false} autoComplete="off"
              aria-invalid={!!urlErr} data-testid="brain-url" />
          </label>
          {url.trim() && urlErr && <div className="brain-warn" role="alert" data-testid="brain-url-error">{urlErr}</div>}
          <div className="brain-hint">Guardada só neste computador/servidor (arquivo privado, fora do Git). Cada projeto tem a sua conversa.</div>
          <label className="brain-lbl">Como abrir
            <select value={pref} onChange={e => setPref(e.target.value)} data-testid="brain-pref">
              <option value="window">Janela própria (recomendado)</option>
              <option value="tab">Nova aba do navegador</option>
            </select>
          </label>
          <div className="brain-hint">{cfg?.embed_reason}</div>
          {msg.text && <div className={msg.kind === 'err' ? 'brain-warn' : 'brain-ok'} role="status" data-testid="brain-msg">{msg.text}</div>}
          <div className="brain-actions">
            <button className="brain-btn brain-btn--primary" onClick={save} disabled={busy || stale || (!!url.trim() && !!urlErr) || (enabled && !url.trim())} data-testid="brain-save">Salvar</button>
            <button className="brain-btn" onClick={() => openBrain(url.trim(), pref, 'cfg')} disabled={!url.trim() || !!urlErr} data-testid="brain-test-open"><Icon name="external" /> Abrir conversa</button>
            <button className="brain-btn brain-btn--danger" onClick={remove} disabled={!cfg?.configured || stale} data-testid="brain-remove"><Icon name="trash" /> Remover</button>
          </div>
          {changed && cfg?.configured && <div className="brain-hint">A URL foi alterada e ainda não foi salva.</div>}
        </div>
      </div>
    </div>
  )
}
