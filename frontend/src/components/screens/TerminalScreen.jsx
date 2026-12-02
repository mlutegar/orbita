import React, { useEffect, useMemo, useRef, useState } from 'react'
import { useApp, getPathFromKey } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { haptic } from '../../utils/haptics'
import { parseAnsi } from '../../utils/ansi'
import { copyToClipboard } from '../../utils/clipboard'
import useLocalStorage from '../../hooks/useLocalStorage'
import ShortcutGroup from '../terminal/ShortcutGroup'
import ContextSection from '../terminal/ContextSection'
import Icon from '../Icon'

const GLOBAL_KEY = '__global__'

// Comandos digitados que pedem confirmação extra (destrutivos).
const DANGER_RE = /\brm\s+-[a-z]*[rf]|\bgit\s+reset\s+--hard|\bgit\s+clean\s+-[a-z]*f|\b(mkfs|dd|shutdown|reboot|del|format)\b|\brmdir\s+\/s|rd\s+\/s|>\s*\/dev\/sd/i

// Detecta erros de "porta já em uso" em qualquer runtime (Node, Python, Java, .NET, Go…)
const PORT_CONFLICT_RE = /EADDRINUSE|address already in use|port (?:is )?(?:already )?(?:in use|busy)|bind.*EADDRINUSE|listen.*EADDRINUSE|only one usage of each socket|já está em uso/i
// Extrai número de porta de uma linha de erro (ex: ":::3000", ":3000", "port 3000")
const EXTRACT_PORT_RE = /(?:port[:\s]+|:::?|EADDRINUSE[^:]*:)(\d{2,5})\b/i
const LOCALHOST_PORT_RE = /https?:\/\/(?:localhost|127\.0\.0\.1):(\d+)/

// Teclas/atalhos que o teclado do celular não tem à mão (inseridas no cursor).
const SPECIAL_KEYS = ['~', '/', '-', '|', '&&', '.', '*', '"', "'", '>']

/**
 * Terminal por projeto — roda comandos na pasta do projeto (dev server, git, etc.)
 * SEM passar pelo Claude (sem gasto de token). Saída ao vivo via SSE (canal 'term').
 */
export default function TerminalScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, tsIp, lanIp } = state
  const tab = activeKey ? tabs[activeKey] : null

  // ── Slots (vários terminais por aba: dev, git, livre…) ───────────────────
  const termsMap = tab?.terms || {}
  const slots = ['main', ...Object.keys(termsMap).filter(k => k !== 'main')]
  const [slot, setSlot] = useState('main')
  useEffect(() => { if (!slots.includes(slot)) setSlot('main') }, [slots.join(','), slot])
  const slotState = termsMap[slot] || { lines: [], running: false }
  const term = slotState.lines
  const running = !!slotState.running

  const [cmd, setCmd] = useState('')
  const [histIdx, setHistIdx] = useState(-1)
  const [killing, setKilling] = useState(false)  // loading do botão "encerrar processos"

  // ── Detecção de conflito de porta ─────────────────────────────────────────
  const [conflictPort, setConflictPort] = useState(null)   // número da porta em conflito
  const [conflictInfo, setConflictInfo] = useState(null)   // { pid, process, owner_project }
  const [conflictModal, setConflictModal] = useState(false) // modal aberto?
  const [conflictLoading, setConflictLoading] = useState(false)
  const [portInputCurrent, setPortInputCurrent] = useState('')  // novo número de porta para o projeto atual
  const [portInputOther, setPortInputOther] = useState('')      // novo número de porta para o outro projeto

  // ── Detecção de servidor no ar ────────────────────────────────────────────
  const [serverUpPort, setServerUpPort] = useState(null)  // porta detectada como "no ar"
  const logRef = useRef(null)
  const inputRef = useRef(null)
  const stickRef = useRef(true)  // auto-scroll só se o usuário está no fim

  // ── Busca, cópia, timestamps ─────────────────────────────────────────────
  const [showSearch, setShowSearch] = useState(false)
  const [search, setSearch] = useState('')
  const [showTs, setShowTs] = useLocalStorage('termShowTs', false)
  const matchCount = useMemo(() => {
    if (!search) return 0
    const q = search.toLowerCase()
    return term.reduce((n, l) => n + (l.text.toLowerCase().includes(q) ? 1 : 0), 0)
  }, [search, term])

  // ── Histórico de comandos (persistido no backend, cross-device) ─────────
  const projectPath = tab?.path || getPathFromKey(activeKey)
  const npath = projectPath.toLowerCase()
  const histKey = 'termHist:' + npath  // mantido como fallback offline
  const [history, setHistory] = useState([])
  useEffect(() => {
    if (!activeKey) return
    // Tenta carregar do backend (cross-device); cai no localStorage se falhar
    apiFetch('/api/term/history?key=' + encodeURIComponent(activeKey))
      .then(r => r.json())
      .then(j => {
        if (Array.isArray(j.history) && j.history.length > 0) {
          setHistory(j.history)
        } else {
          try { setHistory(JSON.parse(localStorage.getItem(histKey) || '[]')) } catch { setHistory([]) }
        }
      })
      .catch(() => {
        try { setHistory(JSON.parse(localStorage.getItem(histKey) || '[]')) } catch { setHistory([]) }
      })
  }, [activeKey])

  // ── Observações + atalhos (por projeto + globais, compartilhados) ────────
  // (projectPath/npath definidos acima — norm()==lowercase(abspath) no Windows.)
  const pn = state.projectNotes[npath] || { notes: '', shortcuts: [] }
  const gpn = state.projectNotes[GLOBAL_KEY] || { notes: '', shortcuts: [] }

  // ── Atalho rápido: primeiro shortcut do projeto (botão "Subir" no topo) ──
  const allShortcuts = [...pn.shortcuts, ...gpn.shortcuts]
  const quickShortcut = allShortcuts[0] || null

  const [infoOpen, setInfoOpen] = useLocalStorage('termInfoOpen', true)
  const [editingNotes, setEditingNotes] = useState(false)
  const [notesDraft, setNotesDraft] = useState('')
  const [previewOpen, setPreviewOpen] = useState(false)
  const [previewData, setPreviewData] = useState(null) // {preview, summary, chars} | 'loading' | null

  // Hidrata buffer do terminal (do slot atual) sempre que muda aba/slot
  useEffect(() => {
    if (!active || !activeKey) return
    apiFetch('/api/term/output?key=' + encodeURIComponent(activeKey) + '&slot=' + encodeURIComponent(slot))
      .then(r => r.json())
      .then(j => dispatch({ type: 'TERM_SET', key: activeKey, slot, output: j.output, running: j.running }))
      .catch(() => {})
  }, [active, activeKey, slot]) // eslint-disable-line react-hooks/exhaustive-deps

  // Hidrata observações/atalhos (projeto e globais)
  useEffect(() => {
    if (!active || !activeKey) return
    if (projectPath) {
      apiFetch('/api/project-notes?path=' + encodeURIComponent(projectPath))
        .then(r => r.json())
        .then(j => dispatch({ type: 'PROJECT_NOTES_SET', npath: j.npath || npath, notes: j.notes, shortcuts: j.shortcuts, pipeline_prompts: j.pipeline_prompts, project_context: j.project_context, project_context_enabled: j.project_context_enabled }))
        .catch(() => {})
    }
    apiFetch('/api/project-notes?path=' + encodeURIComponent(GLOBAL_KEY))
      .then(r => r.json())
      .then(j => dispatch({ type: 'PROJECT_NOTES_SET', npath: GLOBAL_KEY, notes: j.notes, shortcuts: j.shortcuts, project_context: j.project_context, project_context_enabled: j.project_context_enabled }))
      .catch(() => {})
    setTimeout(() => inputRef.current?.focus(), 50)
  }, [active, activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // scope: 'project' | 'global'
  function persist(scope, notes, shortcuts, project_context, project_context_enabled) {
    if (scope === 'global') {
      const gctx = project_context !== undefined ? project_context : gpn.project_context ?? ''
      const gEn = project_context_enabled !== undefined ? project_context_enabled : (gpn.project_context_enabled ?? true)
      dispatch({ type: 'PROJECT_NOTES_SET', npath: GLOBAL_KEY, notes, shortcuts, project_context: gctx, project_context_enabled: gEn })
      api('/api/project-notes', { path: GLOBAL_KEY, notes, shortcuts, project_context: gctx, project_context_enabled: gEn }).catch(() => {})
      return
    }
    if (!projectPath) return
    const ctx = project_context !== undefined ? project_context : pn.project_context ?? ''
    const en = project_context_enabled !== undefined ? project_context_enabled : (pn.project_context_enabled ?? true)
    dispatch({ type: 'PROJECT_NOTES_SET', npath, notes, shortcuts, project_context: ctx, project_context_enabled: en })
    api('/api/project-notes', { path: projectPath, notes, shortcuts, project_context: ctx, project_context_enabled: en }).catch(() => {})
  }

  function openPreview() {
    setPreviewOpen(true)
    setPreviewData('loading')
    apiFetch('/api/fixed-context-preview?key=' + encodeURIComponent(activeKey || ''))
      .then(r => r.json())
      .then(j => setPreviewData(j))
      .catch(() => setPreviewData({ preview: '', summary: '', chars: 0, error: true }))
  }

  function saveNotes() {
    persist('project', notesDraft, pn.shortcuts)
    setEditingNotes(false)
  }

  function runCmd(c, targetSlot = slot) {
    if (!c || !activeKey) return
    if (targetSlot === slot && running) return  // slot atual ocupado
    haptic(12)
    api('/api/term/run', { key: activeKey, slot: targetSlot, cmd: c }).catch(() => {})
    setHistory(h => {
      const nh = h[h.length - 1] === c ? h : [...h, c].slice(-100)
      try { localStorage.setItem(histKey, JSON.stringify(nh)) } catch {}
      // Persiste no backend (cross-device)
      api('/api/term/history', { key: activeKey, cmd: c }).catch(() => {})
      return nh
    })
    setHistIdx(-1)
  }

  // Nome do próximo terminal livre (t2, t3, …) para esta aba.
  function makeSlotName() {
    const existing = new Set(slots)
    let i = 2; let name = 't' + i
    while (existing.has(name)) { i++; name = 't' + i }
    return name
  }

  function runShortcut(s) {
    if (s.confirm && !window.confirm(`Rodar "${s.name}"?\n\n${s.cmd}`)) return
    if (running) {
      // Slot atual ocupado (ex.: dev server): abre um novo terminal e roda lá.
      const name = makeSlotName()
      dispatch({ type: 'TERM_SET', key: activeKey, slot: name, output: [], running: false })
      setSlot(name)
      runCmd(s.cmd, name)
    } else {
      runCmd(s.cmd)
    }
  }

  // Detecta "porta já em uso" nas últimas linhas do terminal
  useEffect(() => {
    if (!term.length) return
    // Varre as últimas 10 linhas (o erro costuma aparecer no fim do output)
    const recent = term.slice(-10)
    for (const line of recent) {
      if (PORT_CONFLICT_RE.test(line.text)) {
        // Tenta extrair o número da porta da linha de erro
        let port = null
        const m = EXTRACT_PORT_RE.exec(line.text)
        if (m) port = parseInt(m[1], 10)
        // Se não achou na linha de erro, tenta nas vizinhas
        if (!port) {
          for (const l2 of recent) {
            const m2 = /[:\s](\d{2,5})\b/.exec(l2.text)
            if (m2) { port = parseInt(m2[1], 10); break }
          }
        }
        if (port && port !== conflictPort) {
          setConflictPort(port)
          setConflictInfo(null)
          setConflictModal(false)
        }
        return
      }
    }
  }, [term.length]) // eslint-disable-line react-hooks/exhaustive-deps

  // Limpa os banners quando o terminal é limpo
  useEffect(() => {
    if (term.length === 0) {
      setConflictPort(null)
      setConflictInfo(null)
      setConflictModal(false)
      setServerUpPort(null)
    }
  }, [term.length])

  // Detecta URL de localhost no output e confirma via health check
  useEffect(() => {
    if (!term.length || serverUpPort) return
    const recent = term.slice(-15)
    for (const line of recent) {
      const m = LOCALHOST_PORT_RE.exec(line.text)
      if (!m) continue
      const port = parseInt(m[1], 10)
      if (!port) continue
      // Verifica se a porta realmente responde
      apiFetch('/api/ports/health?key=' + encodeURIComponent(activeKey || ''))
        .then(r => r.json())
        .then(d => {
          // health retorna { health: { "port": true/false } }; testa a porta detectada
          if (d.health && d.health[String(port)] === true) {
            setServerUpPort(port)
          } else {
            // Tenta conexão direta à porta (caso não esteja na lista de portas do projeto)
            apiFetch('/api/ports/health?key=__probe__&port=' + port)
              .catch(() => {})
              .then(async r2 => {
                if (!r2) return
                const d2 = await r2.json().catch(() => ({}))
                if (d2?.health?.[String(port)]) setServerUpPort(port)
              })
            // Fallback: simplesmente seta — o health check é "melhor esforço"
            setServerUpPort(port)
          }
        })
        .catch(() => {
          // Sem backend: confia no texto do terminal
          setServerUpPort(port)
        })
      break
    }
  }, [term.length]) // eslint-disable-line react-hooks/exhaustive-deps

  // Limpa o banner de "servidor no ar" se o processo parou
  useEffect(() => {
    if (!running) return
    // Se o processo voltou a rodar (restart), limpa o banner anterior
    setServerUpPort(null)
  }, [running])

  // Auto-scroll pro fim só se o usuário já estava no fim (não atrapalha leitura)
  const lastText = term.length ? term[term.length - 1].text : ''
  useEffect(() => {
    const el = logRef.current
    if (el && stickRef.current) el.scrollTop = el.scrollHeight
  }, [term.length, lastText, slot])

  function onLogScroll() {
    const el = logRef.current
    if (!el) return
    stickRef.current = (el.scrollHeight - el.scrollTop - el.clientHeight) < 48
  }

  function run() {
    const c = cmd.trim()
    if (!c) return
    if (DANGER_RE.test(c) &&
        !window.confirm(`Comando potencialmente destrutivo:\n\n${c}\n\nRodar mesmo assim?`)) return
    runCmd(c)
    setCmd('')
  }

  // Insere texto na posição do cursor do campo de comando (teclas especiais).
  function insertKey(txt) {
    haptic(6)
    const el = inputRef.current
    const start = el?.selectionStart ?? cmd.length
    const end = el?.selectionEnd ?? cmd.length
    const next = cmd.slice(0, start) + txt + cmd.slice(end)
    setCmd(next)
    requestAnimationFrame(() => {
      try { el?.focus(); const p = start + txt.length; el?.setSelectionRange(p, p) } catch {}
    })
  }

  function histPrev() {
    if (!history.length) return
    const idx = histIdx < 0 ? history.length - 1 : Math.max(0, histIdx - 1)
    setHistIdx(idx); setCmd(history[idx])
  }
  function histNext() {
    if (histIdx < 0) return
    const idx = histIdx + 1
    if (idx >= history.length) { setHistIdx(-1); setCmd('') }
    else { setHistIdx(idx); setCmd(history[idx]) }
  }

  function stop() {
    if (!activeKey) return
    api('/api/term/stop', { key: activeKey, slot }).catch(() => {})
  }

  function clearLog() {
    if (!activeKey) return
    api('/api/term/clear', { key: activeKey, slot }).catch(() => {})
  }

  async function copyLog() {
    const txt = term.map(l => l.text).join('\n')
    if (!txt) return
    const ok = await copyToClipboard(txt)
    if (ok) haptic(8)
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? 'Saída copiada' : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
  }

  // ── Slots: adicionar / fechar ────────────────────────────────────────────
  function addSlot() {
    if (!activeKey) return
    const name = makeSlotName()
    dispatch({ type: 'TERM_SET', key: activeKey, slot: name, output: [], running: false })
    setSlot(name)
  }
  function closeSlot(s) {
    if (s === 'main' || !activeKey) return
    if (termsMap[s]?.running &&
        !window.confirm(`O terminal "${s}" tem um processo rodando. Fechar e parar o processo?`)) return
    api('/api/term/stop', { key: activeKey, slot: s }).catch(() => {})
    api('/api/term/clear', { key: activeKey, slot: s, remove: true }).catch(() => {})
    // O SSE term_slot_close sincroniza todas as abas do projeto; sem dispatch local
    if (slot === s) setSlot('main')
  }
  const slotLabel = (s) => s === 'main' ? 'Terminal' : s

  // Mata todos os processos (portas em uso + órfãos Python/Node), mantendo o
  // gerenciar_claude (is_self). Reaproveita os endpoints da aba de Portas.
  async function killAllProcesses() {
    if (killing) return
    setKilling(true)
    try {
      let ports = []
      let orphans = []
      try {
        const r = await apiFetch('/api/ports')
        const d = await r.json()
        ports = d.ports || []
      } catch { /* segue com o que tiver */ }
      try {
        const r2 = await apiFetch('/api/ports/orphans')
        const d2 = await r2.json()
        orphans = d2.orphans || []
      } catch { /* órfãos é extra */ }

      // Junta PIDs de portas (exceto o próprio servidor) + órfãos, deduplicado.
      const byPid = new Map()
      for (const p of ports) {
        if (p.is_self) continue
        byPid.set(p.pid, `• :${p.port} — ${p.process} (PID ${p.pid})`)
      }
      for (const o of orphans) {
        if (!byPid.has(o.pid)) byPid.set(o.pid, `• ${o.name} (PID ${o.pid})`)
      }

      if (byPid.size === 0) {
        dispatch({ type: 'SET_FLASH', flash: { text: 'Nenhum processo para fechar', kind: 'ok' } })
        return
      }
      const lines = [...byPid.values()].join('\n')
      if (!confirm(`Fechar ${byPid.size} processo(s), mantendo apenas o gerenciar_claude?\n\n${lines}`)) return

      haptic(12)
      const r = await api('/api/ports/kill_many', { pids: [...byPid.keys()] })
      const d = await r.json()
      if (!d.ok) {
        dispatch({ type: 'SET_FLASH', flash: { text: 'Alguns processos não puderam ser finalizados', kind: 'err' } })
        alert('Alguns processos não puderam ser finalizados:\n' + JSON.stringify(d.errors, null, 2))
      } else {
        dispatch({ type: 'SET_FLASH', flash: { text: `${byPid.size} processo(s) encerrado(s)`, kind: 'ok' } })
      }
    } finally {
      setKilling(false)
    }
  }

  // ── Ações do conflito de porta ────────────────────────────────────────────

  async function loadConflictInfo(port) {
    setConflictLoading(true)
    try {
      const r = await apiFetch('/api/ports/conflict_info?port=' + encodeURIComponent(port))
      const d = await r.json()
      setConflictInfo(d)
      return d
    } catch {
      return null
    } finally {
      setConflictLoading(false)
    }
  }

  async function killConflictPort() {
    if (!conflictPort) return
    setConflictLoading(true)
    try {
      // Busca o PID se ainda não temos
      let info = conflictInfo
      if (!info) info = await loadConflictInfo(conflictPort)
      if (!info?.pid) {
        dispatch({ type: 'SET_FLASH', flash: { text: `Porta ${conflictPort}: processo não encontrado`, kind: 'err' } })
        return
      }
      haptic(12)
      const r = await api('/api/ports/kill_many', { pids: [info.pid] })
      const d = await r.json()
      if (d.ok) {
        dispatch({ type: 'SET_FLASH', flash: { text: `Porta ${conflictPort} liberada (PID ${info.pid} encerrado)`, kind: 'ok' } })
        setConflictPort(null)
        setConflictInfo(null)
        setConflictModal(false)
      } else {
        dispatch({ type: 'SET_FLASH', flash: { text: `Erro ao encerrar processo: ${JSON.stringify(d.errors)}`, kind: 'err' } })
      }
    } finally {
      setConflictLoading(false)
    }
  }

  async function openConflictModal() {
    const info = await loadConflictInfo(conflictPort)
    setConflictInfo(info)
    setPortInputCurrent('')
    setPortInputOther('')
    setConflictModal(true)
  }

  async function changePort(projectKey, newPortStr) {
    const newPort = parseInt(newPortStr, 10)
    if (!newPort || newPort < 1 || newPort > 65535) {
      dispatch({ type: 'SET_FLASH', flash: { text: 'Porta inválida (1-65535)', kind: 'err' } })
      return
    }
    // Portas atuais do projeto (remove a conflitante, adiciona a nova)
    const currentPorts = (conflictInfo?.owner_project?.key === projectKey
      ? (tab?.ports || [])
      : [conflictPort]
    ).filter(p => p !== conflictPort)
    const newPorts = [...new Set([...currentPorts, newPort])]
    try {
      const r = await api('/api/ports/project', { key: projectKey, ports: newPorts })
      const d = await r.json()
      if (d.ok) {
        dispatch({ type: 'SET_FLASH', flash: { text: `Porta atualizada para ${newPort} (reinicie o servidor para aplicar)`, kind: 'ok' } })
        setConflictModal(false)
        setConflictPort(null)
        setConflictInfo(null)
      } else {
        dispatch({ type: 'SET_FLASH', flash: { text: 'Erro ao salvar porta', kind: 'err' } })
      }
    } catch {
      dispatch({ type: 'SET_FLASH', flash: { text: 'Erro de conexão', kind: 'err' } })
    }
  }

  // Esc fecha o painel de atalhos/observações (quando aberto e a tela está ativa)
  useEffect(() => {
    if (!active) return
    function onEsc(e) {
      if (e.key !== 'Escape') return
      if (editingNotes) { setEditingNotes(false); e.stopPropagation(); return }
      if (infoOpen) { setInfoOpen(false); e.stopPropagation(); return }
    }
    window.addEventListener('keydown', onEsc, true) // capture — tem prioridade sobre o handler global
    return () => window.removeEventListener('keydown', onEsc, true)
  }, [active, infoOpen, editingNotes]) // eslint-disable-line react-hooks/exhaustive-deps

  function onKeyDown(e) {
    if (e.key === 'Enter') { e.preventDefault(); run(); return }
    if (e.key === 'ArrowUp' && history.length) { e.preventDefault(); histPrev() }
    if (e.key === 'ArrowDown' && histIdx >= 0) { e.preventDefault(); histNext() }
  }

  const streamColor = (s) =>
    s === 'in' ? '#7dd3fc'
    : s === 'ok' ? '#4ade80'
    : s === 'err' ? '#f87171'
    : s === 'exit' ? '#fbbf24'
    : 'inherit'

  return (
    <div className={'scr' + (active ? ' on' : '')} id="terminal">
      <div className="top">
        <button
          className="icon-btn"
          onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'chat' })}
          title="Voltar ao chat"
          style={{ fontWeight: 700 }}
        >‹</button>
        <div className="title"><Icon name="monitor" /> Terminal — {tab?.name || 'projeto'}</div>
        {quickShortcut && (
          <button
            className={'term-quick-btn' + (running ? ' running' : '')}
            onClick={() => runShortcut(quickShortcut)}
            title={running ? `"${quickShortcut.name}" rodando em outro slot` : `Rodar: ${quickShortcut.cmd}`}
          ><Icon name="play" /> {quickShortcut.name}</button>
        )}
        {running && (
          <span style={{
            fontSize: '11px', fontWeight: 700, padding: '2px 7px', borderRadius: '10px',
            background: 'var(--green-dim)', color: 'var(--t-green)', whiteSpace: 'nowrap', flexShrink: 0,
          }}><Icon name="dot" /> rodando</span>
        )}
        <button
          className={'icon-btn' + (showSearch ? ' on' : '')}
          onClick={() => setShowSearch(v => !v)}
          title="Buscar na saída"
        ><Icon name="search" /></button>
        <button
          className={'icon-btn' + (showTs ? ' on' : '')}
          onClick={() => setShowTs(v => !v)}
          title="Mostrar horário de cada linha"
        ><Icon name="clock" /></button>
        <button className="icon-btn" onClick={copyLog} title="Copiar saída"><Icon name="copy" /></button>
        <button
          className={'icon-btn' + (killing ? ' improve-btn--loading' : '')}
          onClick={killAllProcesses}
          disabled={killing}
          title="Fechar todos os processos (mantém o gerenciar_claude)"
          style={{ background: killing ? undefined : 'var(--red, #dc2626)' }}
        >{killing ? <Icon name="working" /> : <Icon name="stop" />}</button>
        <button className="icon-btn" onClick={clearLog} title="Limpar terminal"><Icon name="eraser" /></button>
      </div>

      {/* ── Slots (terminais) ─────────────────────────── */}
      <div className="term-slots">
        {slots.map(s => (
          <span key={s} className={'term-slot' + (s === slot ? ' on' : '')}>
            <button className="term-slot-btn" onClick={() => setSlot(s)}>
              {termsMap[s]?.running ? <><Icon name="dot" />{" "}</> : ''}{slotLabel(s)}
            </button>
            {s !== 'main' && (
              <button className="term-slot-x" onClick={() => closeSlot(s)} title="Fechar terminal">×</button>
            )}
          </span>
        ))}
        <button className="term-slot-add" onClick={addSlot} title="Novo terminal nesta aba">＋</button>
      </div>

      {showSearch && (
        <div className="term-search">
          <input
            className="txt"
            placeholder="buscar na saída…"
            value={search}
            onChange={e => setSearch(e.target.value)}
            autoCapitalize="off" autoCorrect="off" spellCheck={false}
            autoFocus
          />
          <span className="term-search-count">{search ? `${matchCount} linha(s)` : ''}</span>
          {search && <button className="icon-btn" onClick={() => setSearch('')} title="Limpar busca">×</button>}
        </div>
      )}

      <div className="term-info">
        <button
          className="term-info-head"
          onClick={() => setInfoOpen(o => !o)}
          title="Observações e atalhos do projeto"
        >
          <span>{infoOpen ? <Icon name="chevron-down" /> : <Icon name="chevron-right" />} <Icon name="pin" /> Observações & atalhos</span>
          {(pn.shortcuts.length + gpn.shortcuts.length) > 0 && (
            <span className="term-info-count">{pn.shortcuts.length + gpn.shortcuts.length}</span>
          )}
        </button>

        {infoOpen && (
          <div className="term-info-body">
            {/* ── Contexto base do projeto (enviado ao Claude) ── */}
            <ContextSection
              icon={<Icon name="brain" />}
              title="Contexto base do projeto"
              value={pn.project_context}
              enabled={pn.project_context_enabled ?? true}
              placeholder={"+ Adicionar contexto para o Claude (stack, convenções, restrições…)"}
              badgeTitle="Contexto ativo — injetado em toda mensagem deste projeto"
              onSave={(t) => persist('project', pn.notes, pn.shortcuts, t)}
              onToggleEnabled={(en) => persist('project', pn.notes, pn.shortcuts, undefined, en)}
            />

            {/* ── Contexto para todos os projetos (global) ── */}
            <ContextSection
              icon={<Icon name="globe" />}
              title="Contexto para todos os projetos"
              value={gpn.project_context}
              enabled={gpn.project_context_enabled ?? true}
              placeholder={"+ Adicionar contexto global (aplica-se a todos os projetos)"}
              badgeTitle="Contexto global — injetado em toda mensagem, em qualquer projeto"
              onSave={(t) => persist('global', gpn.notes, gpn.shortcuts, t)}
              onToggleEnabled={(en) => persist('global', gpn.notes, gpn.shortcuts, undefined, en)}
            />

            {/* ── Aviso de custo + preview do que será injetado ── */}
            <div className="term-ctx-foot">
              <span className="term-ctx-note" title="O contexto fixo é reenviado a cada mensagem e consome tokens continuamente — mantenha enxuto.">
                ⓘ Injetado em <b>toda</b> mensagem (consome tokens). Ordem: global → projeto → sessão. Use <code>{'//'}</code> no início para pular.
              </span>
              <button className="term-ctx-preview-btn" onClick={openPreview} title="Ver exatamente o que será enviado ao Claude">
                <Icon name="eye" /> Ver contexto fixo
              </button>
            </div>

            {previewOpen && (
              <div className="term-ctx-preview">
                <div className="term-ctx-preview-head">
                  <span>Contexto fixo (como o Claude recebe)</span>
                  <button className="icon-btn" onClick={() => setPreviewOpen(false)} title="Fechar">×</button>
                </div>
                {previewData === 'loading' ? (
                  <div style={{ opacity: 0.6, padding: 8 }}>Carregando…</div>
                ) : previewData?.error ? (
                  <div style={{ opacity: 0.6, padding: 8 }}>Não foi possível carregar o preview.</div>
                ) : previewData?.preview ? (
                  <>
                    <pre className="term-ctx-preview-body">{previewData.preview}</pre>
                    <div className="term-ctx-preview-meta">
                      {previewData.summary} · {previewData.chars.toLocaleString('pt-BR')} caracteres
                    </div>
                  </>
                ) : (
                  <div style={{ opacity: 0.6, padding: 8 }}>Nenhum contexto fixo ativo — nada será injetado.</div>
                )}
              </div>
            )}

            {/* ── Observações ─────────────────────────── */}
            {editingNotes ? (
              <div className="term-notes-edit">
                <textarea
                  className="txt"
                  rows={3}
                  placeholder="Ex.: sobe na porta 3000; rodar o backend antes…"
                  value={notesDraft}
                  onChange={e => setNotesDraft(e.target.value)}
                />
                <div className="term-info-actions">
                  <button onClick={saveNotes} style={{ background: 'var(--green)' }}>Salvar</button>
                  <button onClick={() => setEditingNotes(false)}>Cancelar</button>
                </div>
              </div>
            ) : (
              <div
                className="term-notes"
                onClick={() => { setNotesDraft(pn.notes); setEditingNotes(true) }}
                title="Toque para editar"
              >
                {pn.notes
                  ? <span style={{ whiteSpace: 'pre-wrap' }}>{pn.notes}</span>
                  : <span style={{ opacity: 0.5 }}>+ Adicionar observação (ex.: porta 3000)</span>}
              </div>
            )}

            {/* ── Atalhos do projeto ──────────────────── */}
            <ShortcutGroup
              label="Atalhos do projeto"
              disabled={!projectPath}
              shortcuts={pn.shortcuts}
              running={running}
              onRun={runShortcut}
              onChange={(list) => persist('project', pn.notes, list)}
            />

            {/* ── Atalhos globais ─────────────────────── */}
            <ShortcutGroup
              label="Atalhos globais (todos os projetos)"
              shortcuts={gpn.shortcuts}
              running={running}
              onRun={runShortcut}
              onChange={(list) => persist('global', gpn.notes, list)}
            />
          </div>
        )}
      </div>

      <div ref={logRef} className="term-log" onScroll={onLogScroll}>
        {term.length === 0 ? (
          <div style={{ opacity: 0.5 }}>
            Terminal do projeto. Rode comandos direto na pasta — ex.: <b>npm run dev</b>, <b>git status</b>.
            {'\n'}Sem gasto de token do Claude.
          </div>
        ) : term.map((l, i) => (
          <TermLine
            key={i}
            line={l}
            baseColor={streamColor(l.stream)}
            query={search}
            showTs={showTs}
            tsIp={tsIp}
            lanIp={lanIp}
          />
        ))}
      </div>

      {/* ── Banner: servidor no ar ────────────────────────────────────────── */}
      {serverUpPort && !conflictPort && (
        <div className="server-up-banner">
          <span><Icon name="done" /> Servidor no ar na porta <b>{serverUpPort}</b></span>
          <button
            className="server-up-btn"
            onClick={() => {
              const ip = tsIp || lanIp
              const url = ip ? `http://${ip}:${serverUpPort}` : `http://localhost:${serverUpPort}`
              window.open(url, '_blank', 'noopener,noreferrer')
            }}
            title="Abrir no navegador"
          ><Icon name="globe" /> Abrir</button>
          <button
            className="server-up-dismiss"
            onClick={() => setServerUpPort(null)}
            title="Fechar aviso"
          >×</button>
        </div>
      )}

      {/* ── Banner: porta em conflito ──────────────────────────────────────── */}
      {conflictPort && !conflictModal && (
        <div className="port-conflict-banner">
          <span className="port-conflict-icon"><Icon name="warn" /></span>
          <span className="port-conflict-msg">Porta <b>{conflictPort}</b> já está em uso</span>
          <button
            className="port-conflict-btn danger"
            onClick={killConflictPort}
            disabled={conflictLoading}
            title={`Encerrar o processo que usa a porta ${conflictPort}`}
          >{conflictLoading ? <Icon name="working" /> : <><Icon name="dot-err" />{" Fechar porta"}</>}</button>
          <button
            className="port-conflict-btn"
            onClick={openConflictModal}
            disabled={conflictLoading}
            title="Ver qual processo/projeto usa essa porta e opções de resolução"
          >{conflictLoading ? <Icon name="working" /> : <><Icon name="search" />{" Ver quem usa"}</>}</button>
          <button
            className="port-conflict-dismiss"
            onClick={() => { setConflictPort(null); setConflictModal(false) }}
            title="Fechar aviso"
          >×</button>
        </div>
      )}

      {/* ── Modal: resolução de conflito de porta ─────────────────────────── */}
      {conflictModal && (
        <div className="port-conflict-overlay" onClick={() => setConflictModal(false)}>
          <div className="port-conflict-modal" onClick={e => e.stopPropagation()}>
            <div className="port-conflict-modal-title">
              <Icon name="dot-err" /> Conflito na porta <b>{conflictPort}</b>
            </div>

            {conflictLoading && !conflictInfo ? (
              <div style={{ padding: '16px', opacity: 0.7 }}>Carregando informações…</div>
            ) : (
              <>
                {/* Processo em uso */}
                <div className="port-conflict-section">
                  {conflictInfo?.pid ? (
                    <>
                      <div className="port-conflict-row">
                        <span className="port-conflict-label">Processo:</span>
                        <span>{conflictInfo.process || '?'} <span style={{ opacity: 0.6 }}>(PID {conflictInfo.pid})</span></span>
                      </div>
                      {conflictInfo.cmdline && (
                        <div className="port-conflict-cmdline">{conflictInfo.cmdline}</div>
                      )}
                    </>
                  ) : (
                    <div style={{ opacity: 0.6 }}>Nenhum processo encontrado nessa porta agora.</div>
                  )}
                  {conflictInfo?.owner_project ? (
                    <div className="port-conflict-row" style={{ marginTop: 6 }}>
                      <span className="port-conflict-label">Projeto dono:</span>
                      <span className="port-conflict-owner">{conflictInfo.owner_project.name}</span>
                    </div>
                  ) : (
                    <div style={{ opacity: 0.6, marginTop: 6, fontSize: 12 }}>
                      Nenhum projeto monitorado associado a esta porta.
                    </div>
                  )}
                </div>

                {/* Opção 1: fechar a porta */}
                {conflictInfo?.pid && (
                  <div className="port-conflict-action">
                    <button
                      className="port-conflict-action-btn danger"
                      onClick={killConflictPort}
                      disabled={conflictLoading}
                    >
                      <Icon name="dot-err" /> Encerrar processo (PID {conflictInfo.pid}) e liberar porta {conflictPort}
                    </button>
                  </div>
                )}

                {/* Opção 2: mudar porta do projeto ATUAL */}
                {activeKey && (
                  <div className="port-conflict-action">
                    <div className="port-conflict-action-label">
                      <Icon name="edit" /> Mudar a porta monitorada do <b>projeto atual</b> ({tab?.name || getPathFromKey(activeKey).split(/[/\\]/).pop()}):
                    </div>
                    <div className="port-conflict-input-row">
                      <input
                        className="txt port-conflict-input"
                        type="number"
                        min={1024} max={65535}
                        placeholder={`ex: ${conflictPort + 1}`}
                        value={portInputCurrent}
                        onChange={e => setPortInputCurrent(e.target.value)}
                        onKeyDown={e => { if (e.key === 'Enter') changePort(getPathFromKey(activeKey), portInputCurrent) }}
                      />
                      <button
                        className="port-conflict-action-btn"
                        disabled={!portInputCurrent || conflictLoading}
                        onClick={() => changePort(getPathFromKey(activeKey), portInputCurrent)}
                      >Salvar</button>
                    </div>
                    <div className="port-conflict-hint">Apenas atualiza o monitoramento — reinicie o servidor com a nova porta.</div>
                  </div>
                )}

                {/* Opção 3: mudar porta do outro projeto (o dono da porta) */}
                {conflictInfo?.owner_project && conflictInfo.owner_project.key !== getPathFromKey(activeKey) && (
                  <div className="port-conflict-action">
                    <div className="port-conflict-action-label">
                      <Icon name="edit" /> Mudar a porta monitorada de <b>{conflictInfo.owner_project.name}</b>:
                    </div>
                    <div className="port-conflict-input-row">
                      <input
                        className="txt port-conflict-input"
                        type="number"
                        min={1024} max={65535}
                        placeholder={`ex: ${conflictPort + 1}`}
                        value={portInputOther}
                        onChange={e => setPortInputOther(e.target.value)}
                        onKeyDown={e => { if (e.key === 'Enter') changePort(conflictInfo.owner_project.key, portInputOther) }}
                      />
                      <button
                        className="port-conflict-action-btn"
                        disabled={!portInputOther || conflictLoading}
                        onClick={() => changePort(conflictInfo.owner_project.key, portInputOther)}
                      >Salvar</button>
                    </div>
                    <div className="port-conflict-hint">Apenas atualiza o monitoramento — reinicie o servidor daquele projeto com a nova porta.</div>
                  </div>
                )}
              </>
            )}

            <button className="port-conflict-modal-close" onClick={() => setConflictModal(false)}>Fechar</button>
          </div>
        </div>
      )}

      {/* ── Teclas especiais (celular não tem essas teclas à mão) ── */}
      <div className="term-keys">
        <button className="term-key" onClick={histPrev} title="Comando anterior"><Icon name="arrow-up" /></button>
        <button className="term-key" onClick={histNext} title="Próximo comando"><Icon name="arrow-down" /></button>
        {running && (
          <button className="term-key danger" onClick={stop} title="Parar processo (Ctrl-C)">^C</button>
        )}
        {SPECIAL_KEYS.map(k => (
          <button key={k} className="term-key" onClick={() => insertKey(k)}>{k}</button>
        ))}
      </div>

      <div className="term-input-row">
        <span className="term-prompt">$</span>
        <input
          ref={inputRef}
          className="txt"
          placeholder={running ? 'Aguarde o processo terminar ou toque em Parar…' : 'digite um comando e Enter'}
          value={cmd}
          onChange={e => setCmd(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={running}
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
        />
        {running ? (
          <button onClick={stop} style={{ background: 'var(--red, #dc2626)' }} title="Parar processo"><Icon name="stop-sq" /> Parar</button>
        ) : (
          <button onClick={run} style={{ background: 'var(--green)' }} title="Executar"><Icon name="play" /></button>
        )}
      </div>
    </div>
  )
}

const URL_RE = /(https?:\/\/[^\s()<>"']+)/g
const TS = (ms) => {
  try {
    const d = new Date(ms)
    const p = (n) => String(n).padStart(2, '0')
    return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
  } catch { return '' }
}

/** Quebra um texto em nós React: links clicáveis + destaque de busca. */
function decorate(text, keyBase, query) {
  // 1) fatia por URL
  const parts = []
  let last = 0, m
  URL_RE.lastIndex = 0
  while ((m = URL_RE.exec(text)) !== null) {
    if (m.index > last) parts.push({ t: text.slice(last, m.index), url: null })
    parts.push({ t: m[1], url: m[1] })
    last = URL_RE.lastIndex
  }
  if (last < text.length) parts.push({ t: text.slice(last), url: null })

  const nodes = []
  parts.forEach((p, pi) => {
    if (p.url) {
      nodes.push(
        <a key={`${keyBase}-u${pi}`} href={p.url} target="_blank" rel="noreferrer" className="term-link">
          {p.t}
        </a>,
      )
      return
    }
    if (!query) { nodes.push(p.t); return }
    // 2) destaca ocorrências da busca (case-insensitive)
    const q = query.toLowerCase()
    const low = p.t.toLowerCase()
    let idx = 0, from = 0, sub = 0
    while ((idx = low.indexOf(q, from)) !== -1) {
      if (idx > from) nodes.push(p.t.slice(from, idx))
      nodes.push(<mark key={`${keyBase}-h${pi}-${sub++}`} className="term-mark">{p.t.slice(idx, idx + q.length)}</mark>)
      from = idx + q.length
    }
    if (from < p.t.length) nodes.push(p.t.slice(from))
  })
  return nodes
}

/**
 * Uma linha do terminal. Para saída `out`/`err` interpreta os códigos ANSI
 * (cores, negrito) em <span>s; para linhas próprias usa a cor-base. Também
 * transforma URLs em links, destaca a busca e (opcional) mostra horário.
 */
function TermLine({ line, baseColor, query, showTs, tsIp, lanIp }) {
  const segs = useMemo(
    () => (line.stream === 'out' ? parseAnsi(line.text) : null),
    [line.stream, line.text],
  )
  const dimmed = query && !line.text.toLowerCase().includes(query.toLowerCase())
  const ts = showTs && line.ts ? <span className="term-ts">{TS(line.ts)} </span> : null

  // Melhoria 8: botão 🌐 para abrir no mobile quando linha contém URL localhost
  const localhostMatch = LOCALHOST_PORT_RE.exec(line.text)
  const localhostPort = localhostMatch ? localhostMatch[1] : null
  const mobileIp = tsIp || lanIp
  function openLocalhostPort() {
    if (!localhostPort) return
    const url = mobileIp ? `http://${mobileIp}:${localhostPort}` : `http://localhost:${localhostPort}`
    window.open(url, '_blank', 'noopener,noreferrer')
  }
  const portBtn = localhostPort ? (
    <button
      className="term-port-link"
      onClick={openLocalhostPort}
      title={mobileIp ? `Abrir no mobile: ${mobileIp}:${localhostPort}` : `Abrir: localhost:${localhostPort}`}
    ><Icon name="globe" /></button>
  ) : null

  if (!segs) {
    return (
      <div className={'term-row' + (dimmed ? ' dim' : '')} style={{ color: baseColor, whiteSpace: 'pre-wrap' }}>
        {ts}{decorate(line.text, 'b', query)}{portBtn}
      </div>
    )
  }
  return (
    <div className={'term-row' + (dimmed ? ' dim' : '')} style={{ whiteSpace: 'pre-wrap' }}>
      {ts}
      {segs.map((s, i) => (
        <span key={i} style={s.style}>{decorate(s.text, 's' + i, query)}</span>
      ))}
      {portBtn}
    </div>
  )
}

// ShortcutGroup foi extraído para src/components/terminal/ShortcutGroup.jsx
