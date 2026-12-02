import React, { useState, useRef, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import usePorts, { SERVICE_NAMES } from '../../hooks/usePorts'
import useSwipeClose from '../../hooks/useSwipeClose'
import Icon from '../Icon'

/**
 * Bottom-sheet (mobile) / modal (desktop) para EDITAR o número de uma porta
 * do dev-server do projeto ativo.
 *
 * Fonte de verdade (via usePorts, não duplicada):
 *   - salva via POST /api/ports/project  → claude_web_ports.json (+ _manual_keys)
 *   - recentes via GET /api/ports/history?key=
 *   - status via GET /api/ports/health?key= (TCP connect, com retry/backoff)
 *   - detecção via GET /api/ports/detect?key=
 *   - conflito via GET /api/ports/conflict_info?port=
 *
 * Fluxo: substitui `port` pela nova no array tab.ports, salva, reconecta o
 * browser embutido (se aberto na porta antiga), revalida health com retry e,
 * se não responder, oferece voltar para a anterior.
 */
export default function PortEditSheet({ port, onClose, onOpenUrl }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const activeTab = tabs[activeKey]
  const {
    ports, savePorts, fetchHistory, checkPortHealth, detectPorts, checkConflict,
    isValidPort,
  } = usePorts()

  const [val, setVal] = useState(String(port))
  const [useDefault, setUseDefault] = useState(true)
  const [history, setHistory] = useState([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [conflict, setConflict] = useState(null)     // owner_project de outro projeto
  const [detecting, setDetecting] = useState(false)
  // status pós-save: null=desconhecido, true=conectado, false=sem resposta
  const [health, setHealth] = useState(null)
  const [checking, setChecking] = useState('')       // texto do progresso do health
  const [revertTo, setRevertTo] = useState(null)     // porta anterior p/ reverter

  const inputRef = useRef(null)
  const sheetRef = useRef(null)
  const swipe = useSwipeClose(onClose)

  const parsed = parseInt(val, 10)
  const valid = /^\d+$/.test(val.trim()) && isValidPort(parsed)
  const serviceName = valid ? SERVICE_NAMES[parsed] : SERVICE_NAMES[port]

  useEffect(() => { setTimeout(() => inputRef.current?.focus(), 60) }, [])

  // Recentes (até 5)
  useEffect(() => {
    fetchHistory().then(h => setHistory(h.filter(p => p !== port)))
  }, [fetchHistory, port])

  // Checa conflito (debounced) sempre que a porta digitada muda
  useEffect(() => {
    if (!valid || parsed === port) { setConflict(null); return }
    let alive = true
    const tid = setTimeout(async () => {
      const owner = await checkConflict(parsed)
      if (!alive) return
      const base = (k) => String(k || '').split('::')[0]
      if (owner && base(owner.key) !== base(activeKey)) setConflict(owner)
      else setConflict(null)
    }, 450)
    return () => { alive = false; clearTimeout(tid) }
  }, [val, valid, parsed, port, activeKey, checkConflict])

  // ── A11y: focus trap + Escape dentro do sheet ──
  const onKeyDownTrap = useCallback((e) => {
    if (e.key === 'Escape') { onClose(); return }
    if (e.key !== 'Tab') return
    const focusables = sheetRef.current?.querySelectorAll(
      'button, input, [tabindex]:not([tabindex="-1"])'
    )
    if (!focusables || !focusables.length) return
    const list = [...focusables].filter(el => !el.disabled && el.offsetParent !== null)
    if (!list.length) return
    const first = list[0], last = list[list.length - 1]
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
  }, [onClose])

  function resetFeedback() { setError(''); setHealth(null); setChecking(''); setRevertTo(null) }

  function validateNow() {
    if (!val.trim()) { setError('Informe uma porta.'); return false }
    if (!valid) { setError('Porta deve ser um número entre 1 e 65535.'); return false }
    setError('')
    return true
  }

  // Reconecta o browser embutido se estiver aberto na porta antiga
  function reconnectBrowser(oldPort, newPort) {
    const url = activeTab?.browserUrl
    if (activeTab?.browserOpen && url && url.includes(':' + oldPort)) {
      const newUrl = url.replace(':' + oldPort, ':' + newPort)
      dispatch({ type: 'BROWSER_URL', key: activeKey, url: '' })
      setTimeout(() => dispatch({ type: 'BROWSER_URL', key: activeKey, url: newUrl }), 50)
    }
  }

  async function runHealth(p) {
    setChecking('Aguardando o serviço subir…')
    const ok = await checkPortHealth(
      p, [0, 1500, 3000],
      (i, n) => setChecking(`Verificando conexão… (${i}/${n})`)
    )
    setChecking('')
    setHealth(ok)
    return ok
  }

  async function handleSave() {
    if (!validateNow()) return
    if (parsed === port) { onClose(); return }
    if (ports.includes(parsed)) { setError('Essa porta já está na lista.'); return }

    const newPorts = [...new Set(ports.map(p => (p === port ? parsed : p)))]
    setSaving(true)
    try {
      await savePorts(newPorts, useDefault)
      setRevertTo(port)
      reconnectBrowser(port, parsed)          // #1 reconexão ativa
      const ok = await runHealth(parsed)       // #2 health com retry
      if (ok && navigator.vibrate) navigator.vibrate(30)  // #11 feedback tátil
    } catch (e) {
      console.error(e)
      setError('Falha ao salvar. Tente novamente.')
    } finally {
      setSaving(false)
    }
  }

  async function handleRevert() {
    if (revertTo == null) return
    const newPorts = [...new Set(ports.map(p => (p === parsed ? revertTo : p)))]
    setSaving(true)
    try {
      await savePorts(newPorts, useDefault)
      reconnectBrowser(parsed, revertTo)
      onClose()
    } catch (e) { console.error(e) } finally { setSaving(false) }
  }

  async function handleDetect() {
    setDetecting(true)
    try {
      const found = await detectPorts()
      const first = found.find(p => p !== port) ?? found[0]
      if (first) { setVal(String(first)); resetFeedback() }
      else setError('Nenhuma porta em execução detectada.')
    } finally { setDetecting(false) }
  }

  const saved = revertTo != null

  return (
    <div className="menu-overlay" onClick={onClose}>
      <div
        className="menu-sheet port-edit-sheet"
        ref={sheetRef}
        role="dialog"
        aria-modal="true"
        aria-label={`Editar porta ${port}`}
        onClick={e => e.stopPropagation()}
        onKeyDown={onKeyDownTrap}
        {...swipe}
      >
        <div className="menu-handle" />
        <div className="menu-section-title">
          <Icon name="plug" /> Editar porta :{port}
          {serviceName && <span className="port-edit-service"> · {serviceName}</span>}
        </div>

        <div className="port-edit-body">
          <label className="port-edit-field-label" htmlFor="port-edit-input">Porta</label>
          <div className="port-edit-input-row">
            <input
              id="port-edit-input"
              ref={inputRef}
              type="text"
              inputMode="numeric"
              pattern="[0-9]*"
              enterKeyHint="done"
              className="port-edit-input"
              value={val}
              disabled={saving}
              onChange={e => { setVal(e.target.value.replace(/[^\d]/g, '')); resetFeedback() }}
              onKeyDown={e => { if (e.key === 'Enter') handleSave() }}
            />
            <button
              type="button"
              className="port-edit-detect-btn"
              onClick={handleDetect}
              disabled={detecting || saving}
              title="Detectar porta em execução"
            >
              {detecting ? <Icon name="working" /> : <><Icon name="search" />{" Detectar"}</>}
            </button>
          </div>

          {serviceName && valid && (
            <div className="port-edit-hint">Serviço típico nessa porta: {serviceName}</div>
          )}
          {error && <div className="port-edit-error" role="alert" aria-live="assertive">{error}</div>}
          {conflict && (
            <div className="port-edit-warn" role="status" aria-live="polite">
              <Icon name="warn" /> :{parsed} já é usada pelo projeto <b>{conflict.name}</b>.
            </div>
          )}

          {/* Recentes */}
          {history.length > 0 && (
            <div className="port-edit-recents">
              <span className="port-edit-recents-label">Recentes:</span>
              {history.slice(0, 5).map(p => (
                <button
                  key={p}
                  type="button"
                  className="port-history-chip"
                  onClick={() => { setVal(String(p)); resetFeedback(); inputRef.current?.focus() }}
                >:{p}</button>
              ))}
            </div>
          )}

          {/* Usar como padrão */}
          <label className="port-edit-checkbox">
            <input
              type="checkbox"
              checked={useDefault}
              disabled={saving}
              onChange={e => setUseDefault(e.target.checked)}
            />
            <span>Usar como padrão (salva no projeto, vale nas próximas sessões)</span>
          </label>
          {!useDefault && (
            <div className="port-edit-hint">Desmarcado: vale só nesta sessão (não é salvo no projeto).</div>
          )}

          {/* Status pós-save */}
          {(saved || checking) && (
            <div
              className={`port-edit-status ${health === true ? 'ok' : health === false ? 'bad' : 'unknown'}`}
              role="status"
              aria-live="polite"
            >
              {checking
                ? checking
                : health === true
                  ? <><Icon name="dot-ok" />{" Conectado — algo respondendo em :"}{parsed}</>
                  : health === false
                    ? <><Icon name="dot-err" />{" Sem resposta em :"}{parsed}</>
                    : <><Icon name="dot-idle" />{" Não foi possível verificar a porta."}</>}
              {!checking && health === false && (
                <button type="button" className="port-edit-revert-btn" onClick={handleRevert} disabled={saving}>
                  <Icon name="undo" /> Voltar para :{revertTo}
                </button>
              )}
            </div>
          )}
        </div>

        <div className="port-edit-actions">
          {onOpenUrl && (
            <button type="button" className="port-edit-link-btn" onClick={() => onOpenUrl(valid ? parsed : port)}>
              <Icon name="globe" /> Abrir URL
            </button>
          )}
          <div style={{ flex: 1 }} />
          <button type="button" className="port-edit-cancel-btn" onClick={onClose} disabled={saving}>
            Cancelar
          </button>
          <button type="button" className="port-edit-save-btn" onClick={handleSave} disabled={!valid || saving}>
            {saving ? '…' : saved ? 'Salvar de novo' : 'Salvar'}
          </button>
        </div>
      </div>
    </div>
  )
}
