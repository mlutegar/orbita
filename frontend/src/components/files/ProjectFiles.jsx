import React, { useState, useEffect, useCallback, useRef } from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import FileTree from './FileTree'
import FileViewer from './FileViewer'
import useIsMobile from '../../hooks/useIsMobile'
import { baseName, iconForKind, kindOf, projectIdOf } from '../../utils/fileKinds'

/** Aba "Arquivos · <projeto>": árvore à esquerda, visualizador com abas internas à direita
 *  (no celular: árvore numa tela, visualizador em outra, com voltar). */
export default function ProjectFiles({ project, name, active }) {
  const { state, dispatch } = useApp()
  const isMobile = useIsMobile()
  const storeKey = `pfOpen:${project}`
  const [files, setFiles] = useState(() => {
    try { const v = JSON.parse(localStorage.getItem(storeKey) || '{}'); return { list: v.list || [], cur: v.cur || null } } catch { return { list: [], cur: null } }
  })
  const [view, setView] = useState('tree')            // celular: 'tree' | 'viewer'
  const lastReq = useRef(null)

  useEffect(() => { try { localStorage.setItem(storeKey, JSON.stringify(files)) } catch { /* sem storage */ } }, [files, storeKey])

  const openRel = useCallback((rel, { replace } = {}) => {
    if (!rel) return
    setFiles(f => {
      let list = f.list
      if (replace && f.cur && list.includes(f.cur) && !list.includes(rel)) list = list.map(x => (x === f.cur ? rel : x))
      else if (!list.includes(rel)) list = [...list, rel]
      return { list, cur: rel }
    })
    setView('viewer')
  }, [])

  // pedidos vindos de fora (Arquivos gerados, links de caminho, menu, Telegram)
  const req = state.filesOpenReq
  useEffect(() => {
    if (!req || req.project !== project || lastReq.current === req.n) return
    lastReq.current = req.n
    openRel(req.rel)
  }, [req, project, openRel])

  function closeFile(rel) {
    setFiles(f => {
      const list = f.list.filter(x => x !== rel)
      let cur = f.cur
      if (cur === rel) { const i = f.list.indexOf(rel); cur = list[Math.min(i, list.length - 1)] || null }
      return { list, cur }
    })
  }

  // menciona no chat: insere o caminho na caixa de texto da última aba do projeto
  function mention(rel) {
    const id = projectIdOf(project)
    const keys = state.tabOrder.filter(k => state.tabs[k] && projectIdOf(state.tabs[k].path) === id)
    const key = keys[keys.length - 1]
    if (!key) {
      dispatch({ type: 'SET_FLASH', flash: { text: 'Nenhuma aba aberta deste projeto para receber o caminho', kind: 'err' } })
      return
    }
    dispatch({ type: 'SWITCH_TAB', key })
    setTimeout(() => window.dispatchEvent(new CustomEvent('orbita:insert-text', { detail: { text: rel } })), 200)
  }

  function back() {
    if (isMobile && view === 'viewer') setView('tree')
    else dispatch({ type: 'SET_SCREEN', screen: state.activeKey && state.tabs[state.activeKey] ? 'chat' : 'picker' })
  }

  const cur = files.cur
  const paneView = isMobile ? view : 'both'

  return (
    <div className={'pf-root' + (active ? ' on' : '')} data-view={paneView} data-testid="project-files" data-project={project}>
      <div className="pf-top">
        <button className="pf-back" onClick={back} aria-label="Voltar" data-testid="pf-back"><Icon name="chevron-left" /></button>
        <div className="pf-top-title" title={project}>
          <Icon name="folder-open" />
          <span className="pf-top-name">{isMobile && view === 'viewer' && cur ? baseName(cur) : `Arquivos · ${name}`}</span>
        </div>
        {isMobile && view === 'viewer' && (
          <button className="pf-btn" onClick={() => setView('tree')} title="Árvore de pastas" aria-label="Árvore de pastas"><Icon name="folder" /></button>
        )}
        <button className="pf-btn" onClick={() => dispatch({ type: 'FILES_CLOSE', project })} title="Fechar a aba Arquivos" aria-label="Fechar aba Arquivos" data-testid="pf-close"><Icon name="x" /></button>
      </div>
      <div className="pf-body">
        <aside className="pf-side">
          <FileTree project={project} selected={cur} active={active && (!isMobile || view === 'tree')} onOpen={rel => openRel(rel)} />
        </aside>
        <section className="pf-main">
          {files.list.length > 0 && (
            <div className="pf-otabs" role="tablist">
              {files.list.map(rel => (
                <div key={rel} role="tab" aria-selected={rel === cur} className={'pf-otab' + (rel === cur ? ' on' : '')} title={rel}
                  onClick={() => setFiles(f => ({ ...f, cur: rel }))}>
                  <Icon name={iconForKind(kindOf(rel))} />
                  <span className="pf-otab-name">{baseName(rel)}</span>
                  <button className="pf-otab-x" onClick={e => { e.stopPropagation(); closeFile(rel) }} aria-label={`Fechar ${baseName(rel)}`}><Icon name="x" /></button>
                </div>
              ))}
            </div>
          )}
          {cur ? (
            <FileViewer key={cur} project={project} rel={cur} onOpenRel={rel => openRel(rel)}
              onNavigate={rel => openRel(rel, { replace: true })} onMention={mention} />
          ) : (
            <div className="pf-empty" data-testid="pf-placeholder">
              <Icon name="folder-open" size="lg" />
              <div className="pf-empty-title">Escolha um arquivo</div>
              <div className="pf-empty-sub">Imagens, Markdown, PDF, código, CSV, vídeo e áudio abrem aqui, sem baixar.</div>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
