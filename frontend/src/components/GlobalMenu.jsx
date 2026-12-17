import React, { useEffect, useRef } from 'react'
import { useApp } from '../context/AppContext'
import { useUiActions } from '../context/UiActionsContext'
import { useAuthContext } from '../context/AuthContext'
import { T } from '../api'
import SessionFilesPanel from './chat/SessionFilesPanel'
import useSwipeClose from '../hooks/useSwipeClose'
import useInstallPrompt from '../hooks/useInstallPrompt'
import useChatActions from '../hooks/useChatActions'
import useNativeWindows from '../hooks/useNativeWindows'
import { useMobileLinkAvailable } from './MobileLinkModal'
import Icon from './Icon'
import useGroupByProject from '../hooks/useGroupByProject'

/**
 * Menu único do app (☰) — vale para todas as telas (desktop e mobile).
 * Reúne, num só lugar:
 *  - Ações da aba ativa (Terminal, URL do front, modelo, interromper, limpar,
 *    exportar, fechar) — antes viviam num bottom-sheet da ChatScreen.
 *  - Navegação (Projetos, Sessões, Prompts).
 *  - Sistema (Uso/custo, Portas, Configurações, Instalar).
 *
 * Itens que já existem de forma persistente na Sidebar (desktop) e na BottomNav
 * (mobile) — "Todas as abas", "Nova aba" — NÃO se repetem aqui. "Tema" só aparece
 * no mobile (no desktop ele já fica na Sidebar).
 *
 * Acessibilidade: role="menu", Esc fecha, foco inicial no 1º item e navegação
 * com ↑/↓ (com wrap) entre os itens.
 */
export default function GlobalMenu() {
  const { state, dispatch } = useApp()
  const { menuOpen, screen, theme, backend, geminiModel, tabBarMode = 'hidden' } = state
  const { canInstall, promptInstall } = useInstallPrompt()
  const { invoke } = useUiActions()
  const { activeKey, activeTab, closeTab, clearChat, interrupt } = useChatActions()
  const { user, dbEnabled, logout } = useAuthContext()

  const mobileLinkOk = useMobileLinkAvailable()
  const nw = useNativeWindows()   // P1.4: só existe no app desktop deste computador
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || '')
  const byProject = useGroupByProject()   // P44: atalho da opção de Configurações > Abas
  const close = () => dispatch({ type: 'SET_MENU', open: false })
  const swipe = useSwipeClose(close)
  const sheetRef = useRef(null)
  const triggerRef = useRef(null)

  // Esc fecha + foco inicial no primeiro item ao abrir. Ao fechar, devolve o
  // foco ao elemento que abriu o menu (☰ / ⋯) — acessibilidade.
  useEffect(() => {
    if (!menuOpen) return
    triggerRef.current = document.activeElement
    const onKey = e => {
      if (e.key === 'Escape') { e.preventDefault(); close() }
    }
    window.addEventListener('keydown', onKey)
    const t = setTimeout(() => {
      sheetRef.current?.querySelector('.menu-item')?.focus()
    }, 20)
    return () => {
      window.removeEventListener('keydown', onKey)
      clearTimeout(t)
      const el = triggerRef.current
      if (el && typeof el.focus === 'function') setTimeout(() => el.focus(), 0)
    }
  }, [menuOpen]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!menuOpen) return null

  // Navegação por teclado entre os itens do menu (setas, com wrap).
  const onMenuKeyDown = e => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    const items = [...(sheetRef.current?.querySelectorAll('.menu-item') || [])]
    if (!items.length) return
    const i = items.indexOf(document.activeElement)
    const dir = e.key === 'ArrowDown' ? 1 : -1
    const next = (i + dir + items.length) % items.length
    items[next].focus()
  }

  const go = target => { close(); dispatch({ type: 'SET_SCREEN', screen: target }) }
  const openAdmin = () => {
    close()
    dispatch({ type: 'SET_SCREEN', screen: 'settings' })
    window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'admin-usuarios' }))
  }
  const openUsage = () => { close(); invoke('openUsage') }
  const toggleTheme = () => dispatch({ type: 'SET_THEME', theme: theme === 'light' ? 'dark' : 'light' })
  const install = () => { close(); promptInstall() }
  // A UI de edição de URL e o model-picker vivem na ChatScreen — garanta que ela
  // esteja visível antes de disparar o handler.
  const editFrontUrl = () => { close(); dispatch({ type: 'SET_SCREEN', screen: 'chat' }); invoke('openFrontUrlEdit') }
  const openModelPicker = () => { close(); dispatch({ type: 'SET_SCREEN', screen: 'chat' }); invoke('openModelPicker') }

  const weburl = activeTab?.weburl || null
  const hasTab = !!activeKey && !!activeTab
  // Marca o item da tela atual como ativo.
  const cls = target => 'menu-item' + (screen === target ? ' menu-item--active' : '')
  // Props de item de navegação: classe ativa + aria-current (leitores de tela).
  const nav = target => ({
    className: cls(target),
    role: 'menuitem',
    'aria-current': screen === target ? 'page' : undefined,
  })

  return (
    <div className="menu-overlay" onClick={close}>
      <div
        className="menu-sheet"
        ref={sheetRef}
        role="menu"
        aria-label="Menu do aplicativo"
        onKeyDown={onMenuKeyDown}
        onClick={e => e.stopPropagation()}
        {...swipe}
      >
        <div className="menu-handle" />

        {/* ── Ações da aba ativa ──────────────────────────────── */}
        {hasTab && (
          <>
            <div className="menu-section-title">Aba</div>
            <button className={cls('terminal')} role="menuitem" onClick={() => go('terminal')}>
              <Icon name="monitor" /> Terminal do projeto {activeTab?.termRunning ? <><Icon name="dot" />{" "}</> : ''}
            </button>
            {weburl && (
              <a className="menu-item" role="menuitem" href={weburl} target="_blank" rel="noopener noreferrer" onClick={close}>
                <Icon name="globe" /> Abrir front-end
              </a>
            )}
            <button className="menu-item" role="menuitem" onClick={editFrontUrl}>
              {weburl ? <><Icon name="edit" />{" Editar URL do front"}</> : <><Icon name="pin" />{" Definir URL do front"}</>}
            </button>
            {backend === 'antigravity' && (
              <button className="menu-item" role="menuitem" onClick={openModelPicker}>
                <Icon name="sparkles" /> Trocar modelo ({geminiModel?.replace('gemini-', 'G').replace(/-/g, ' ')})
              </button>
            )}
            <button className="menu-item menu-item--warn" role="menuitem" onClick={() => { close(); interrupt() }}>
              <Icon name="stop-sq" /> Interromper Claude
            </button>
            <button className="menu-item" role="menuitem" onClick={() => { close(); clearChat() }}>
              <Icon name="eraser" /> Limpar conversa
            </button>
            <a
              className="menu-item"
              role="menuitem"
              href={`/api/export?key=${encodeURIComponent(activeKey)}&t=${encodeURIComponent(T)}`}
              download
              onClick={close}
            >
              <Icon name="upload" /> Exportar conversa (.md)
            </a>
            {nw.available && (
              <>
                <button className="menu-item" role="menuitem" data-testid="menu-open-in-window" onClick={() => { close(); nw.openTab(activeKey) }}>
                  <Icon name="external" /> Abrir em nova janela
                </button>
                <button className="menu-item" role="menuitem" data-testid="menu-move-to-window" onClick={() => { close(); nw.moveTab(activeKey) }}>
                  <Icon name="shuffle" /> Mover para nova janela
                </button>
              </>
            )}
            <SessionFilesPanel inline onAction={close} />
            <button className="menu-item menu-item--danger" role="menuitem" onClick={() => { close(); closeTab() }}>
              <Icon name="x" /> Fechar esta aba
            </button>
          </>
        )}

        {/* ── Navegação ───────────────────────────────────────── */}
        <div className="menu-section-title">Ir para</div>
        <button {...nav('picker')} onClick={() => go('picker')}><Icon name="folder-open" /> Projetos</button>
        <button {...nav('tab_history')} onClick={() => go('tab_history')}><Icon name="layers" /> Histórico de abas</button>
        <button {...nav('session_history')} onClick={() => go('session_history')}><Icon name="library" /> Sessões anteriores</button>
        <button {...nav('prompt_history')} onClick={() => go('prompt_history')}><Icon name="scroll" /> Histórico de prompts</button>

        {/* ── Sistema ─────────────────────────────────────────── */}
        <div className="menu-section-title">Sistema</div>
        <button className="menu-item" role="menuitem" onClick={openUsage}><Icon name="coins" /> Ver uso / custo</button>
        {mobileLinkOk && (
          <button className="menu-item" role="menuitem" onClick={() => { close(); invoke('openMobileLink') }}><Icon name="phone" /> Abrir no celular</button>
        )}
        <button {...nav('ports')} onClick={() => go('ports')}><Icon name="plug" /> Portas do sistema</button>
        <button {...nav('project_ports')} onClick={() => go('project_ports')}><Icon name="copy" /> Portas dos projetos</button>
        <button {...nav('file_download')} onClick={() => go('file_download')}><Icon name="download" /> Baixar arquivo do PC</button>
        <button {...nav('image_gen')} onClick={() => go('image_gen')}><Icon name="palette" /> Gerar Imagem (DALL-E)</button>
        <button {...nav('obrain')} onClick={() => go('obrain')} data-testid="menu-obrain"><Icon name="brain" /> Órbita Brain</button>
        <button {...nav('settings')} onClick={() => go('settings')}><Icon name="settings" /> Configurações</button>
        {/* P56: abre a seção Administração das Configurações (uma tela só) */}
        {dbEnabled && user?.is_admin && (
          <button {...nav('admin')} data-testid="menu-admin-users" onClick={openAdmin}><Icon name="users" /> Administração</button>
        )}
        <button className="menu-item" role="menuitem" data-testid="menu-group-by-project" aria-pressed={byProject.on}
          onClick={() => byProject.setOn(!byProject.on)}>
          <Icon name="menu" /> Agrupar abas por projeto: {byProject.on ? 'ligado' : 'desligado'}
        </button>
        <button className="menu-item" role="menuitem" onClick={() => dispatch({ type: 'SET_TABBAR_MODE' })}>
          {tabBarMode === 'hidden'
            ? <><Icon name="layers" />{" Barra de abas: oculta (tocar: só no PC)"}</>
            : tabBarMode === 'mobile'
              ? <><Icon name="layers" />{" Barra de abas: só no PC (tocar: sempre)"}</>
              : <><Icon name="layers" />{" Barra de abas: sempre (tocar: ocultar)"}</>}
        </button>
        {/* Tema: só no mobile (no desktop já está na Sidebar). */}
        <button className="menu-item menu-item--mobile-only" role="menuitem" onClick={toggleTheme}>
          {theme === 'light' ? <><Icon name="moon" />{" Tema escuro"}</> : <><Icon name="sun" />{" Tema claro"}</>}
        </button>
        {canInstall && (
          <button className="menu-item" role="menuitem" onClick={install}><Icon name="phone" /> Instalar app</button>
        )}

        {/* ── Aplicativo (ações destrutivas separadas por um divisor) ── */}
        <div className="menu-section-title">Aplicativo</div>
        {nw.available && (
          <>
            <button className="menu-item" role="menuitem" data-testid="menu-new-window" onClick={() => { close(); nw.openNew() }}>
              <Icon name="external" /> Nova janela <span style={{ marginLeft: 'auto', opacity: 0.6, fontSize: 12 }}>{isMac ? '⌘N' : 'Ctrl+N'}</span>
            </button>
            <button className="menu-item" role="menuitem" data-testid="menu-windows" onClick={() => { close(); window.dispatchEvent(new CustomEvent('orbita-open-windows')) }}>
              <Icon name="layers" /> Janelas…
            </button>
          </>
        )}
        {/* "Criar pasta" depende do contexto da tela de Projetos. */}
        {screen === 'picker' && (
          <button className="menu-item" role="menuitem" onClick={() => { close(); invoke('createFolder') }}>
            <Icon name="folder" /> Criar nova pasta
          </button>
        )}
        <button className="menu-item" role="menuitem" onClick={() => { close(); invoke('saveState') }}>
          <Icon name="drive" /> Salvar estado agora
        </button>
        <div className="menu-divider" role="separator" />
        <button className="menu-item menu-item--warn" role="menuitem" onClick={() => { close(); invoke('restartApp') }}>
          <Icon name="refresh" /> Reiniciar aplicação
        </button>
        <button className="menu-item menu-item--danger" role="menuitem" onClick={() => { close(); invoke('shutdownApp') }}>
          <Icon name="power" /> Encerrar aplicação
        </button>

        {/* ── Conta ───────────────────────────────────────────── */}
        {dbEnabled && user && (
          <>
            <div className="menu-section-title">Conta</div>
            <div className="menu-item" style={{ opacity: 0.7, cursor: 'default', fontSize: '13px' }}>
              <Icon name="user" /> {user.name || user.email}
            </div>
            <button
              className="menu-item menu-item--danger"
              role="menuitem"
              onClick={() => { close(); logout() }}
            >
              <Icon name="logout" /> Sair
            </button>
          </>
        )}
      </div>
    </div>
  )
}
