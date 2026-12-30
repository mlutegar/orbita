// P10.1.42 — barra do modo Arquivos: Recentes, raízes permitidas e "Adicionar pasta…".
import React, { useEffect } from 'react'
import { Clock, FolderPlus } from 'lucide-react'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import Icon from '../Icon'
import { useArq, arqSet, loadRoots, openRecent, openFolder, removeRoot } from './arqStore'

/** Barra recolhida (desktop): Recentes, pastas e Adicionar. */
export function RailArquivos({ railButton }) {
  const { state, dispatch } = useApp()
  const arq = useArq()
  useEffect(() => { if (arq.roots === null) loadRoots() }, [arq.roots])
  const go = (fn) => { fn(); if (state.screen !== 'arquivos') dispatch({ type: 'SET_SCREEN', screen: 'arquivos' }) }
  return (
    <div className="rail-section rail-scroll" data-testid="rail-arquivos">
      {railButton({ k: 'arq-recent', icon: <Clock size={18} />, tip: 'Recentes', active: arq.view === 'recent', onClick: () => go(openRecent) })}
      {(arq.roots || []).map(r => railButton({ k: 'arq:' + r.id, icon: <Icon name="folder" />, tip: r.name, active: arq.view === 'browse' && arq.root === r.id, onClick: () => go(() => openFolder(r.id)) }))}
      {railButton({ k: 'arq-add', icon: <FolderPlus size={18} />, tip: 'Adicionar pasta…', onClick: () => go(() => arqSet({ picking: true })) })}
    </div>
  )
}

export default function SidebarArquivos({ onNavigate }) {
  const { state, dispatch } = useApp()
  const { invoke } = useUiActions()
  const arq = useArq()
  useEffect(() => { if (arq.roots === null) loadRoots() }, [arq.roots])
  const go = (fn) => { fn(); if (state.screen !== 'arquivos') dispatch({ type: 'SET_SCREEN', screen: 'arquivos' }); onNavigate?.() }

  async function remove(r) {
    const ok = await invoke('confirm', {
      title: 'Remover da lista',
      message: `“${r.name}” sai do modo Arquivos. Nada é apagado no disco.`,
      confirmLabel: 'Remover',
    })
    if (!ok) return
    const err = await removeRoot(r.id)
    if (err) dispatch({ type: 'SET_FLASH', flash: { text: err, kind: 'err' } })
  }

  return (
    <div className="arq-side" data-testid="sb-arquivos">
      <button type="button" className={'arq-side-row' + (arq.view === 'recent' ? ' on' : '')} data-testid="arq-sb-recent" onClick={() => go(openRecent)}>
        <Clock size={15} /> <span className="arq-side-name">Recentes</span>
      </button>
      <div className="arq-side-title">Pastas</div>
      {(arq.roots || []).map(r => (
        <div key={r.id} className={'arq-side-item' + (arq.view === 'browse' && arq.root === r.id ? ' on' : '')}>
          <button type="button" className="arq-side-row" title={r.path} data-testid="arq-sb-root" onClick={() => go(() => openFolder(r.id))}>
            <Icon name="folder" /> <span className="arq-side-name">{r.name}</span>
          </button>
          <button type="button" className="arq-side-x" title="Remover da lista (não apaga nada)" aria-label={`Remover ${r.name} da lista`} onClick={() => remove(r)}>
            <Icon name="x" />
          </button>
        </div>
      ))}
      {arq.roots && !arq.roots.length && <div className="arq-side-empty">{arq.rootsError || 'Nenhuma pasta ainda.'}</div>}
      <button type="button" className="arq-side-row arq-side-add" data-testid="arq-sb-add" onClick={() => go(() => arqSet({ picking: true }))}>
        <FolderPlus size={15} /> <span className="arq-side-name">Adicionar pasta…</span>
      </button>
    </div>
  )
}
