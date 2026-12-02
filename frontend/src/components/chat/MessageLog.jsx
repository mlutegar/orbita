import React, { useEffect, useRef, useState, useCallback, useMemo, forwardRef, useImperativeHandle } from 'react'
import { useApp } from '../../context/AppContext'
import { apiFetch, T } from '../../api'
import Message from './Message'
import AgentBlock from './AgentBlock'
import BgProcessBlock from './BgProcessBlock'
import Icon from '../Icon'

// "📌 Pedido original" — 1ª mensagem do usuário, sempre acessível no topo (BUG 1)
function PinnedOriginal({ item }) {
  const [open, setOpen] = useState(false)
  if (!item) return null
  const text = item.text || ''
  return (
    <div style={{ alignSelf: 'stretch', border: '1px solid var(--border)', borderRadius: 10, background: 'var(--card)', overflow: 'hidden' }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{ width: '100%', textAlign: 'left', background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--fg)', padding: '8px 12px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}
        title="Pedido original desta conversa"
      >
        <span>{open ? <Icon name="chevron-down" /> : <Icon name="chevron-right" />}</span>
        <span style={{ fontWeight: 600 }}><Icon name="pin" /> Pedido original</span>
        {!open && <span style={{ color: 'var(--muted)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>· {text.slice(0, 60)}</span>}
      </button>
      {open && (
        <div style={{ padding: '0 12px 10px', fontSize: 14, whiteSpace: 'pre-wrap', color: 'var(--z200)' }}>{text}</div>
      )}
    </div>
  )
}

// Quantidade de grupos renderizados inicialmente em conversas longas.
// O usuário pode carregar mais clicando no botão no topo.
const PAGE_SIZE = 80

// ── Grupo colapsável de mensagens de ferramenta ──────────────────────────────
function ToolGroup({ entries, tabKey }) {
  const [open, setOpen] = useState(false)
  const toolCount = entries.filter(e => e.item.type === 'tool').length
  const label = toolCount === 1 ? '1 operação' : `${toolCount} operações`
  const names = [...new Set(entries.filter(e => e.item.type === 'tool').map(e => e.item.name).filter(Boolean))]
  const namesStr = names.slice(0, 3).join(', ') + (names.length > 3 ? '…' : '')
  return (
    <div className="tool-group">
      <button className="tool-group-toggle" onClick={() => setOpen(o => !o)}>
        <span className="tool-group-arrow">{open ? <Icon name="chevron-down" /> : <Icon name="chevron-right" />}</span>
        <Icon name="wrench" /> {label}{namesStr ? ` · ${namesStr}` : ''}
      </button>
      {open && (
        <div className="tool-group-body">
          {entries.map(({ item, index }) => (
            <Message key={index} item={item} tabKey={tabKey} />
          ))}
        </div>
      )}
    </div>
  )
}

const MessageLog = forwardRef(function MessageLog(props, apiRef) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const logRef = useRef(null)
  const [loadingOlder, setLoadingOlder] = useState(false)

  // Controla se o usuário está "preso" no fundo (auto-scroll ativo)
  const pinnedRef = useRef(true)
  const [showScrollBtn, setShowScrollBtn] = useState(false)

  // Ref para throttle do scroll
  const scrollThrottleRef = useRef(null)

  const activeTab = activeKey ? tabs[activeKey] : null
  const items = activeTab?.items || []

  // Todos os índices de items que são mensagens do usuário
  const userMsgIndices = useMemo(
    () => items.reduce((acc, item, i) => {
      if (item.type === 'user') acc.push(i)
      return acc
    }, []),
    [items]
  )

  // Map inverso: itemIndex → posição em userMsgIndices (evita indexOf no render)
  const itemIndexToUserPos = useMemo(() => {
    const m = new Map()
    userMsgIndices.forEach((itemIdx, pos) => m.set(itemIdx, pos))
    return m
  }, [userMsgIndices])

  // Agrupa itens consecutivos de ferramenta/resultado + detecta mensagens agrupadas
  const groupedItems = useMemo(() => {
    const groups = []
    let toolBatch = null
    let prevType = null
    items.forEach((item, i) => {
      if (item.type === 'agent_block') {
        // Blocos de agente sempre quebram o grupo de tools e ficam sozinhos
        toolBatch = null
        groups.push({ type: 'agent_block', item, index: i })
        prevType = 'agent_block'
        return
      }
      if (item.type === 'bg_process') {
        // Processos em background ficam isolados
        toolBatch = null
        groups.push({ type: 'bg_process', item, index: i })
        prevType = 'bg_process'
        return
      }
      const isTool = item.type === 'tool' || item.type === 'result_out'
      if (isTool) {
        if (!toolBatch) {
          toolBatch = { type: 'tool_group', entries: [], startIndex: i }
          groups.push(toolBatch)
        }
        toolBatch.entries.push({ item, index: i })
        prevType = 'tool'
      } else {
        toolBatch = null
        const isGrouped = item.type === 'assistant' && prevType === 'assistant'
        groups.push({ type: 'single', item, index: i, isGrouped })
        prevType = item.type
      }
    })
    return groups
  }, [items])

  // Índice da última mensagem do assistente (para cursor piscante durante streaming)
  const lastAssistantIndex = useMemo(() => {
    for (let i = items.length - 1; i >= 0; i--) {
      if (items[i].type === 'assistant') return i
    }
    return -1
  }, [items])

  // Paginação: quantos grupos exibir (do final para o início)
  // Começa mostrando os últimos PAGE_SIZE grupos; cresce conforme o usuário pede mais.
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE)
  const hiddenCount = Math.max(0, groupedItems.length - visibleCount)
  const visibleGroups = hiddenCount > 0 ? groupedItems.slice(hiddenCount) : groupedItems

  // Resetar paginação ao trocar de aba (sempre começa do fundo)
  useEffect(() => { setVisibleCount(PAGE_SIZE) }, [activeKey])

  // Índice de navegação corrente (-1 = no fundo, sem mensagem selecionada)
  const [navIndex, setNavIndex] = useState(-1)

  // Array de refs, um por mensagem de usuário
  const userMsgRefsRef = useRef([])
  userMsgRefsRef.current = userMsgIndices.map(
    (_, pos) => userMsgRefsRef.current[pos] ?? React.createRef()
  )

  // Carrega mensagens ANTERIORES do servidor (histórico durável paginado) (BUG 1)
  const loadOlder = useCallback(async () => {
    if (!activeKey || loadingOlder) return
    setLoadingOlder(true)
    try {
      const withSeq = items.find(i => typeof i.seq === 'number')
      const before = withSeq ? withSeq.seq : 0
      const r = await apiFetch(`/api/history?key=${encodeURIComponent(activeKey)}&before_seq=${before}&limit=40&t=${encodeURIComponent(T)}`)
      const d = await r.json()
      if (d.ok && Array.isArray(d.items) && d.items.length) {
        const el = logRef.current
        const prevH = el ? el.scrollHeight : 0
        dispatch({ type: 'HISTORY_PREPEND', key: activeKey, items: d.items, hasMore: d.has_more })
        // mantém a posição visual após inserir no topo
        requestAnimationFrame(() => {
          if (el) el.scrollTop = el.scrollHeight - prevH + el.scrollTop
        })
      } else {
        dispatch({ type: 'HISTORY_PREPEND', key: activeKey, items: [], hasMore: false })
      }
    } catch { /* ignore */ } finally {
      setLoadingOlder(false)
    }
  }, [activeKey, items, loadingOlder, dispatch])

  // Rola pro fundo se estiver pinned
  const scrollToBottom = useCallback((force = false) => {
    const el = logRef.current
    if (!el) return
    if (force || pinnedRef.current) {
      el.scrollTop = el.scrollHeight
    }
  }, [])

  // Navega até a mensagem de usuário na posição `pos`
  const navigateToUserMsg = useCallback((pos) => {
    const el = userMsgRefsRef.current[pos]?.current
    if (!el) return
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    pinnedRef.current = false
    setNavIndex(pos)
  }, [])

  // Expõe navegação para componentes externos (ex.: PromptJumpPanel)
  useImperativeHandle(apiRef, () => ({
    jumpToUserMsg: (pos) => navigateToUserMsg(pos),
    userMsgCount: () => userMsgIndices.length,
  }), [navigateToUserMsg, userMsgIndices.length])

  // Listener para scrollar até uma mensagem pelo índice (busca na sidebar)
  useEffect(() => {
    function onScrollToMessage(e) {
      const { tabKey, index } = e.detail || {}
      if (tabKey !== activeKey) return
      const el = logRef.current
      if (!el) return
      // Expande paginação se necessário
      const groupIdx = groupedItems.findIndex(g =>
        g.index === index || (g.entries && g.entries.some(entry => entry.index === index))
      )
      if (groupIdx >= 0) {
        const hidden = Math.max(0, groupedItems.length - visibleCount)
        if (groupIdx < hidden) {
          setVisibleCount(groupedItems.length)
        }
      }
      // Scroll após render
      requestAnimationFrame(() => {
        const target = el.querySelector(`[data-msg-index="${index}"]`)
        if (target) {
          target.scrollIntoView({ behavior: 'smooth', block: 'center' })
          pinnedRef.current = false
          setShowScrollBtn(true)
          // Flash highlight
          target.style.transition = 'background 0.2s'
          target.style.background = 'rgb(250 204 21 / 0.12)'
          setTimeout(() => { target.style.background = '' }, 1800)
        }
      })
    }
    window.addEventListener('scrollToMessageIndex', onScrollToMessage)
    return () => window.removeEventListener('scrollToMessageIndex', onScrollToMessage)
  }, [activeKey, groupedItems, visibleCount])

  // Vai para a mensagem anterior
  const goToPrevUserMsg = useCallback(() => {
    const current = navIndex === -1 ? userMsgIndices.length : navIndex
    const next = current - 1
    if (next >= 0) navigateToUserMsg(next)
  }, [navIndex, userMsgIndices.length, navigateToUserMsg])

  // Vai para a próxima mensagem; se já está na última, vai para o fundo
  const goToNextUserMsg = useCallback(() => {
    const next = navIndex + 1
    if (next < userMsgIndices.length) {
      navigateToUserMsg(next)
    } else {
      pinnedRef.current = true
      scrollToBottom(true)
      setShowScrollBtn(false)
      setNavIndex(-1)
    }
  }, [navIndex, userMsgIndices.length, navigateToUserMsg, scrollToBottom])

  // Detecta se o usuário rolou pra cima (desativa auto-scroll) — throttled para 100ms
  const handleScroll = useCallback((e) => {
    if (scrollThrottleRef.current) return
    const el = e.currentTarget
    scrollThrottleRef.current = setTimeout(() => {
      scrollThrottleRef.current = null
      if (!el) return
      const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
      const atBottom = distanceFromBottom < 80
      pinnedRef.current = atBottom
      setShowScrollBtn(!atBottom)
      if (atBottom) setNavIndex(-1)
    }, 100)
  }, [])

  // Auto-scroll quando chegam novas mensagens
  useEffect(() => {
    scrollToBottom()
  }, [items, scrollToBottom])

  // Persistência de scroll por aba (#11)
  const scrollPositions = React.useRef({})
  const prevKeyRef = React.useRef(activeKey)

  useEffect(() => {
    // Salva posição da aba anterior
    const prevKey = prevKeyRef.current
    if (prevKey && prevKey !== activeKey && logRef.current) {
      scrollPositions.current[prevKey] = logRef.current.scrollTop
    }
    prevKeyRef.current = activeKey

    // Restaura posição da nova aba (só se não estiver no fundo)
    if (activeKey && scrollPositions.current[activeKey] !== undefined) {
      const saved = scrollPositions.current[activeKey]
      requestAnimationFrame(() => {
        if (logRef.current) logRef.current.scrollTop = saved
      })
    }
    setNavIndex(-1)
  }, [activeKey])

  // Fix iOS: quando o teclado abre, o visualViewport encolhe.
  // Reposicionamos o scroll pra compensar.
  useEffect(() => {
    const vv = window.visualViewport
    if (!vv) return

    function onViewportResize() {
      // Só reage se o usuário estava no fundo
      if (pinnedRef.current) {
        // Pequeno delay pra garantir que o DOM já ajustou
        requestAnimationFrame(() => scrollToBottom(true))
      }
    }

    vv.addEventListener('resize', onViewportResize)
    vv.addEventListener('scroll', onViewportResize)
    return () => {
      vv.removeEventListener('resize', onViewportResize)
      vv.removeEventListener('scroll', onViewportResize)
    }
  }, [scrollToBottom])

  return (
    <div style={{ position: 'relative', flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
      <div
        id="log"
        className="log"
        ref={logRef}
        onScroll={handleScroll}
      >
        {/* Wrapper centralizado max-w-3xl */}
        <div style={{ maxWidth: 768, margin: '0 auto', width: '100%', padding: '24px 24px 8px', display: 'flex', flexDirection: 'column', gap: 24 }}>
          {items.length === 0 && (
            <div className="log-empty">
              <span className="log-empty-icon"><Icon name="chat" /></span>
              <span>Envie uma mensagem para começar</span>
            </div>
          )}

          {/* Pedido original fixado (sempre acessível, mesmo em conversas longas) */}
          {activeTab?.firstUser && <PinnedOriginal item={activeTab.firstUser} />}

          {/* Carregar do SERVIDOR mensagens anteriores (histórico durável) — só quando
              não há mais itens ocultos em memória para mostrar primeiro */}
          {activeTab?.historyHasMore && hiddenCount === 0 && (
            <button
              onClick={loadOlder}
              disabled={loadingOlder}
              style={{
                alignSelf: 'center', background: 'transparent',
                border: '1px solid var(--border)', borderRadius: 20,
                color: 'var(--fg-muted, var(--z500))', cursor: 'pointer',
                fontSize: 12, padding: '5px 16px',
              }}
            >
              {loadingOlder ? '⟳ Carregando…' : <><Icon name="arrow-up" />{" Carregar mensagens anteriores"}</>}
            </button>
          )}

          {/* Botão "carregar mais" — aparece quando há mensagens ocultas no topo */}
          {hiddenCount > 0 && (
            <button
              onClick={() => setVisibleCount(c => c + PAGE_SIZE)}
              style={{
                alignSelf: 'center', background: 'transparent',
                border: '1px solid var(--border)', borderRadius: 20,
                color: 'var(--fg-muted, var(--z500))', cursor: 'pointer',
                fontSize: 12, padding: '5px 16px',
              }}
            >
              <Icon name="arrow-up" /> Carregar {Math.min(PAGE_SIZE, hiddenCount)} mensagens mais antigas ({hiddenCount} ocultas)
            </button>
          )}

          {visibleGroups.map((g) => {
            if (g.type === 'agent_block') {
              return (
                <AgentBlock key={`ab-${g.index}`} agentId={g.item.agent_id} tabKey={activeKey} />
              )
            }
            if (g.type === 'bg_process') {
              return (
                <BgProcessBlock key={`bg-${g.index}`} item={g.item} />
              )
            }
            if (g.type === 'tool_group') {
              if (g.entries.length <= 1) {
                const { item, index } = g.entries[0]
                return <Message key={index} item={item} tabKey={activeKey} />
              }
              return <ToolGroup key={`tg-${g.startIndex}`} entries={g.entries} tabKey={activeKey} />
            }
            const { item, index, isGrouped } = g
            const isStreaming = activeTab?.busy && index === lastAssistantIndex
            return (
              <Message
                key={index}
                data-msg-index={index}
                item={item}
                tabKey={activeKey}
                isGrouped={isGrouped}
                isStreaming={isStreaming}
                ref={itemIndexToUserPos.has(index) ? userMsgRefsRef.current[itemIndexToUserPos.get(index)] : null}
              />
            )
          })}

          {/* Indicador "Claude digitando..." */}
          {activeTab?.busy && (
            <div className="typing-indicator-wrap">
              <div className="typing-indicator">
                <span /><span /><span />
              </div>
              {activeTab.currentTool && (
                <span className="typing-tool-label"><Icon name="wrench" /> {activeTab.currentTool}</span>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Botões de navegação: aparecem quando o usuário rola pra cima */}
      {showScrollBtn && (
        <div className="scroll-nav-btns">
          <button
            className="scroll-to-bottom scroll-nav-up"
            onClick={goToPrevUserMsg}
            disabled={navIndex === 0 || userMsgIndices.length === 0}
            title="Mensagem anterior"
          >
            <Icon name="arrow-up" />
          </button>
          <button
            className="scroll-to-bottom scroll-nav-down"
            onClick={goToNextUserMsg}
            disabled={navIndex === -1 || userMsgIndices.length === 0}
            title="Próxima mensagem"
          >
            <Icon name="arrow-down" />
          </button>
          <button
            className="scroll-to-bottom scroll-nav-end"
            onClick={() => { pinnedRef.current = true; scrollToBottom(true); setShowScrollBtn(false); setNavIndex(-1) }}
            title="Ir para o fim"
          >
            ⤵
          </button>
        </div>
      )}
    </div>
  )
})

export default MessageLog
