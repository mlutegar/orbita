import React, { useState, useRef, useLayoutEffect, useEffect } from 'react'
import useIsMobile from '../hooks/useIsMobile'
import { releaseKeyboardPrime } from '../utils/primeKeyboard'
import { NAME_MAX, NAME_TEMPLATES, baseName } from '../utils/tabName'
import { TAG_ICONS } from '../utils/iconMap'
import Icon from './Icon'
import { TAG_ORDER } from '../context/AppContext'

/**
 * Modal de nome de aba — UM só para aba nova, duplicada e renomear.
 * PC: diálogo centralizado. Celular (<= 899px): bottom sheet acima do teclado,
 * com o campo já focado e o texto selecionado.
 *
 * Enter confirma, Esc cancela.
 */
export default function TabNameModal({
  mode,                 // 'new' | 'duplicate' | 'rename'
  title,
  projectPath,
  initialName = '',
  models = null,        // lista [{id,name}] — se vier, mostra o seletor de modelo
  initialModel = '',
  defaultModelId = '',
  groups = null,        // [{id,name}] — se vier, mostra o seletor de grupo
  initialGroupId = '',
  showTag = false,
  initialTag = '',
  showRemember = true,
  showCloseOrig = false,   // só duplicar: "Fechar a aba original depois de duplicar"
  initialCloseOrig = false,
  confirmLabel = 'Abrir',
  onNameChange,         // (valor) => void — usado p/ rascunho
  onConfirm,            // ({ name, remember, model, groupId, tag, closeOrig })
  onCancel,
  onSkip,               // só mode 'new'
  onRestore,            // opcional: botão "Restaurar nome original" (renomear projeto)
  restoreLabel = 'Restaurar nome original',
  inputLabel = 'Nome da aba',
  onDontAsk,            // só mode 'new'
}) {
  const isMobile = useIsMobile()
  const [name, setName] = useState(initialName)
  const [remember, setRemember] = useState(false)
  const [model, setModel] = useState(initialModel)
  const [groupId, setGroupId] = useState(initialGroupId)
  const [tag, setTag] = useState(initialTag)
  const [closeOrig, setCloseOrig] = useState(initialCloseOrig)
  const [kbOffset, setKbOffset] = useState(0)
  const inputRef = useRef(null)

  // Foco + seleção assim que monta (antes do paint) — digitar já substitui o nome.
  useLayoutEffect(() => {
    const el = inputRef.current
    if (el) { el.focus({ preventScroll: true }); el.select() }
    releaseKeyboardPrime()
  }, [])

  // Bottom sheet: sobe junto com o teclado (visualViewport).
  useEffect(() => {
    if (!isMobile || !window.visualViewport) return undefined
    const vv = window.visualViewport
    const apply = () => setKbOffset(Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop)))
    apply()
    vv.addEventListener('resize', apply)
    vv.addEventListener('scroll', apply)
    return () => { vv.removeEventListener('resize', apply); vv.removeEventListener('scroll', apply) }
  }, [isMobile])

  function change(v) {
    const val = v.slice(0, NAME_MAX)
    setName(val)
    onNameChange && onNameChange(val)
  }
  function prefixEmoji(emoji) {
    const rest = name.replace(/^\p{Extended_Pictographic}+\s*/u, '').trimStart()
    change(`${emoji} ${rest}`)
    inputRef.current?.focus()
  }
  function confirm() { onConfirm({ name, remember, model, groupId, tag, closeOrig }) }

  const folder = baseName(projectPath)
  const sheet = isMobile
  return (
    <>
      <div className="tnm-overlay" onClick={onCancel} />
      <div
        className={'tnm-modal ' + (sheet ? 'tnm-sheet' : 'tnm-dialog')}
        style={sheet ? { bottom: kbOffset } : undefined}
        role="dialog" aria-modal="true" aria-labelledby="tnm-title"
        data-layout={sheet ? 'sheet' : 'dialog'}
        data-mode={mode}
      >
        {sheet && <div className="tnm-handle" />}
        <div className="tnm-title" id="tnm-title">{title}</div>
        <div className="tnm-proj" title={projectPath}><Icon name="folder" size="sm" /> {folder}</div>

        <div className="tnm-chips" aria-label="Tags">
          {TAG_ICONS.map(t => (
            <button key={t.key} type="button" className="tnm-chip tnm-emoji" data-tag={t.key}
                    onClick={() => prefixEmoji(t.emoji)} aria-label={`Tag ${t.label}`} title={t.label}><Icon name={t.key} /></button>
          ))}
        </div>
        {mode === 'new' && (
          <div className="tnm-chips" aria-label="Modelos de nome">
            {NAME_TEMPLATES.map(t => (
              <button key={t} type="button" className="tnm-chip" onClick={() => { change(t); inputRef.current?.focus() }}>{t}</button>
            ))}
          </div>
        )}

        <div className="tnm-inrow">
          <input
            ref={inputRef}
            className="tnm-input"
            type="text"
            value={name}
            maxLength={NAME_MAX}
            inputMode="text"
            enterKeyHint="done"
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
            placeholder={folder}
            onChange={e => change(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter') { e.preventDefault(); confirm() }
              if (e.key === 'Escape') { e.preventDefault(); onCancel() }
            }}
            aria-label={inputLabel}
          />
          {name && (
            <button type="button" className="tnm-clear" onClick={() => { change(''); inputRef.current?.focus() }}
                    aria-label="Limpar nome (usar nome da pasta)">×</button>
          )}
        </div>
        <div className="tnm-count">{name.length}/{NAME_MAX}</div>

        {(models || groups || showTag) && (
          <div className="tnm-fields">
            {models && (
              <label className="tnm-field">
                <span>Modelo</span>
                <select value={model} onChange={e => setModel(e.target.value)} aria-label="Modelo">
                  {models.map(m => (
                    <option key={m.id} value={m.id}>{m.name}{m.id === defaultModelId ? ' (padrão)' : ''}</option>
                  ))}
                </select>
              </label>
            )}
            {groups && (
              <label className="tnm-field">
                <span>Grupo</span>
                <select value={groupId} onChange={e => setGroupId(e.target.value)} aria-label="Grupo">
                  <option value="">Sem grupo</option>
                  {groups.map(g => <option key={g.id} value={g.id}>{g.name}</option>)}
                </select>
              </label>
            )}
            {showTag && (
              <label className="tnm-field">
                <span>Tag</span>
                <select value={tag} onChange={e => setTag(e.target.value)} aria-label="Tag">
                  <option value="">Sem tag</option>
                  {TAG_ORDER.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </label>
            )}
          </div>
        )}

        {showRemember && (
          <label className="tnm-check">
            <input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)} />
            Lembrar este nome para o projeto
          </label>
        )}

        {showCloseOrig && (
          <label className="tnm-check" data-testid="tnm-close-orig">
            <input type="checkbox" checked={closeOrig} onChange={e => setCloseOrig(e.target.checked)} />
            Fechar a aba original depois de duplicar
          </label>
        )}

        <div className="tnm-actions">
          {onDontAsk && (
            <button className="tnm-btn tnm-ghost" onClick={onDontAsk}
                    title="Não perguntar o nome ao abrir (volte a ativar em Configurações > Abas)">
              Não perguntar
            </button>
          )}
          {onRestore && (
            <button className="tnm-btn tnm-ghost" onClick={onRestore} data-testid="tnm-restore">{restoreLabel}</button>
          )}
          <span className="tnm-spacer" />
          {onSkip && <button className="tnm-btn" onClick={onSkip}>Pular</button>}
          {!onSkip && <button className="tnm-btn" onClick={onCancel}>Cancelar</button>}
          <button className="tnm-btn tnm-primary" onClick={confirm}>{confirmLabel}</button>
        </div>
      </div>
    </>
  )
}
