import React, { useState, useRef, useEffect, useCallback } from 'react'
import { useApp } from '../context/AppContext'
import { api } from '../api'
import { haptic } from '../utils/haptics'
import Icon from './Icon'

// Estimativa grosseira: ~4 chars por token
const CHARS_PER_TOKEN = 4
const WARN_TOKENS = 4000  // avisa se total de contextos ativos ultrapassar isto

function estimateTokens(text) {
  return Math.ceil((text || '').length / CHARS_PER_TOKEN)
}

/**
 * Modal de gerenciamento de contextos fixos.
 *
 * Props:
 *  - tabKey: string  — chave da aba ativa
 *  - onClose: fn     — fecha o modal
 */
export default function ContextModal({ tabKey, onClose }) {
  const { state, dispatch } = useApp()
  const { contexts, tabs } = state
  const tab = tabs[tabKey]
  const tabPath = tab?.path || ''
  // ── Abas do modal ─────────────────────────────────────────────────────────
  const [activeTab, setActiveTab] = useState('project') // 'project' | 'global' | 'session'

  // ── Estado dos contextos por escopo ───────────────────────────────────────
  const [localGlobal, setLocalGlobal]   = useState(contexts.global || [])
  const [localProject, setLocalProject] = useState([])
  const [localSession, setLocalSession] = useState((contexts.sessions || {})[tabKey] || [])

  // ── Formulário inline ─────────────────────────────────────────────────────
  const [saving, setSaving]         = useState(false)
  const [editingId, setEditingId]   = useState(null)
  const [showForm, setShowForm]     = useState(false)
  const [form, setForm] = useState({ name: '', text: '', model_filter: 'all' })
  const textareaRef = useRef(null)

  // ── Import file input ─────────────────────────────────────────────────────
  const importRef = useRef(null)

  // Carrega contextos do projeto ao abrir
  useEffect(() => {
    if (!tabPath) return
    api(`/api/contexts?path=${encodeURIComponent(tabPath)}&key=${encodeURIComponent(tabKey)}`)
      .then(d => {
        setLocalProject(d.project || [])
        setLocalSession(d.session || [])
      })
      .catch(() => {})
  }, [tabPath, tabKey])

  // Sincroniza via SSE
  useEffect(() => { setLocalGlobal(contexts.global || []) }, [contexts.global])
  useEffect(() => {
    const s = (contexts.sessions || {})[tabKey]
    if (s) setLocalSession(s)
  }, [contexts.sessions, tabKey])

  // ── Helpers ────────────────────────────────────────────────────────────────
  function getList() {
    if (activeTab === 'global') return localGlobal
    if (activeTab === 'session') return localSession
    return localProject
  }
  function setList(fn) {
    if (activeTab === 'global') return setLocalGlobal(fn)
    if (activeTab === 'session') return setLocalSession(fn)
    return setLocalProject(fn)
  }

  function openNewForm() {
    setEditingId(null)
    setForm({ name: '', text: '', model_filter: 'all' })
    setShowForm(true)
    setTimeout(() => textareaRef.current?.focus(), 50)
  }

  function openEditForm(item) {
    setEditingId(item.id)
    setForm({ name: item.name || '', text: item.text || '', model_filter: item.model_filter || 'all' })
    setShowForm(true)
    setTimeout(() => textareaRef.current?.focus(), 50)
  }

  function cancelForm() {
    setShowForm(false)
    setEditingId(null)
    setForm({ name: '', text: '', model_filter: 'all' })
  }

  // ── Salvar / atualizar ────────────────────────────────────────────────────
  async function saveForm() {
    if (!form.text.trim()) return
    setSaving(true)
    haptic(8)
    try {
      const body = {
        scope: activeTab,
        path: tabPath,
        key: tabKey,
        name: form.name.trim(),
        text: form.text.trim(),
        enabled: true,
        model_filter: form.model_filter,
        ...(editingId ? { id: editingId } : {}),
      }
      const res = await api('/api/contexts', { method: 'POST', body: JSON.stringify(body) })
      if (res.ok) {
        const newItem = res.item
        setList(prev => {
          const idx = prev.findIndex(c => c.id === newItem.id)
          if (idx >= 0) { const n = [...prev]; n[idx] = newItem; return n }
          return [...prev, newItem]
        })
        cancelForm()
      }
    } catch (e) {
      console.error(e)
      dispatch({ type: 'SET_FLASH', flash: { text: 'Erro ao salvar contexto.', kind: 'err', duration: 4000 } })
    } finally { setSaving(false) }
  }

  function flashErr(text) {
    dispatch({ type: 'SET_FLASH', flash: { text, kind: 'err', duration: 4000 } })
  }

  // ── Toggle on/off ─────────────────────────────────────────────────────────
  async function toggleEnabled(item) {
    haptic(6)
    const updated = { ...item, enabled: !item.enabled }
    setList(prev => prev.map(c => c.id === item.id ? updated : c))
    try {
      await api('/api/contexts', {
        method: 'POST',
        body: JSON.stringify({ scope: activeTab, path: tabPath, key: tabKey, ...updated }),
      })
    } catch (e) {
      console.error(e)
      setList(prev => prev.map(c => c.id === item.id ? item : c))
      flashErr('Erro ao atualizar contexto.')
    }
  }

  // ── Excluir ───────────────────────────────────────────────────────────────
  async function deleteItem(item) {
    if (!confirm(`Excluir contexto "${item.name || 'sem nome'}"?`)) return
    haptic(10)
    setList(prev => prev.filter(c => c.id !== item.id))
    try {
      await api('/api/contexts/delete', {
        method: 'POST',
        body: JSON.stringify({ scope: activeTab, path: tabPath, key: tabKey, id: item.id }),
      })
    } catch (e) {
      console.error(e)
      setList(prev => [...prev, item].sort((a, b) => (a.order ?? 0) - (b.order ?? 0)))
      flashErr('Erro ao excluir contexto.')
    }
  }

  // ── Reordenar (mover ↑ / ↓) ──────────────────────────────────────────────
  async function moveItem(idx, direction) {
    const list = getList()
    const newIdx = idx + direction
    if (newIdx < 0 || newIdx >= list.length) return
    haptic(4)
    const newList = [...list]
    ;[newList[idx], newList[newIdx]] = [newList[newIdx], newList[idx]]
    setList(() => newList)
    try {
      await api('/api/contexts/reorder', {
        method: 'POST',
        body: JSON.stringify({ scope: activeTab, path: tabPath, key: tabKey, ids: newList.map(c => c.id) }),
      })
    } catch (e) {
      console.error(e)
      flashErr('Erro ao reordenar contextos.')
    }
  }

  // ── Exportar ──────────────────────────────────────────────────────────────
  function exportContexts() {
    const data = {
      version: 1,
      scope: activeTab,
      path: tabPath,
      exported_at: new Date().toISOString(),
      contexts: getList(),
    }
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `contexts_${activeTab}_${new Date().toISOString().slice(0,10)}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  // ── Importar ──────────────────────────────────────────────────────────────
  async function importContexts(e) {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      const text = await file.text()
      const data = JSON.parse(text)
      const items = Array.isArray(data.contexts) ? data.contexts : (Array.isArray(data) ? data : [])
      if (!items.length) { alert('Nenhum contexto encontrado no arquivo.'); return }
      let imported = 0
      for (const item of items) {
        if (!item.text) continue
        // Gera novo ID para evitar colisão
        const body = {
          scope: activeTab, path: tabPath, key: tabKey,
          name: item.name || '', text: item.text,
          enabled: item.enabled !== false,
          model_filter: item.model_filter || 'all',
        }
        const res = await api('/api/contexts', { method: 'POST', body: JSON.stringify(body) })
        if (res.ok) {
          setList(prev => {
            const idx = prev.findIndex(c => c.id === res.item.id)
            if (idx >= 0) { const n = [...prev]; n[idx] = res.item; return n }
            return [...prev, res.item]
          })
          imported++
        }
      }
      haptic(12)
      alert(`${imported} contexto(s) importado(s) com sucesso.`)
    } catch (err) {
      alert('Erro ao importar: ' + err.message)
    } finally {
      e.target.value = ''
    }
  }

  // ── Estimativa de tokens ativos ───────────────────────────────────────────
  const activeTokens = useCallback(() => {
    const all = [...(localGlobal || []), ...(localProject || []), ...(localSession || [])]
    return all.filter(c => c.enabled).reduce((s, c) => s + estimateTokens(c.text), 0)
  }, [localGlobal, localProject, localSession])

  const totalActiveTokens = activeTokens()
  const warnTokens = totalActiveTokens > WARN_TOKENS

  // ── Contadores de abas ────────────────────────────────────────────────────
  const countActive = list => list.filter(c => c.enabled).length
  const currentList = getList()

  // ── Char counter no form ─────────────────────────────────────────────────
  const formChars = form.text.length
  const formTokens = estimateTokens(form.text)
  const formWarn = formTokens > 1500

  return (
    <div className="ctx-modal-overlay" onClick={onClose}>
      <div className="ctx-modal" onClick={e => e.stopPropagation()}>

        {/* Cabeçalho */}
        <div className="ctx-modal-header">
          <span className="ctx-modal-title"><Icon name="pin" /> Contextos Fixos</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {/* Total de tokens ativos */}
            {totalActiveTokens > 0 && (
              <span
                className={`ctx-modal-token-total${warnTokens ? ' warn' : ''}`}
                title={`~${totalActiveTokens.toLocaleString()} tokens de contexto ativos no total`}
              >
                ~{totalActiveTokens.toLocaleString()} tok {warnTokens ? <Icon name="warn" /> : ''}
              </span>
            )}
            <button className="ctx-modal-close" onClick={onClose}><Icon name="x" /></button>
          </div>
        </div>

        {/* Descrição */}
        <p className="ctx-modal-desc">
          Textos injetados automaticamente antes de cada mensagem. Use <code className="ctx-code">{'// '}</code> no início da mensagem para ignorá-los uma vez.
          Variáveis: <code className="ctx-code">{'{{data_hoje}}'}</code> <code className="ctx-code">{'{{nome_projeto}}'}</code> <code className="ctx-code">{'{{caminho}}'}</code> <code className="ctx-code">{'{{dia_semana}}'}</code>
        </p>

        {/* Abas Projeto / Global / Sessão */}
        <div className="ctx-modal-tabs">
          <button
            className={`ctx-modal-tab${activeTab === 'project' ? ' active' : ''}`}
            onClick={() => { setActiveTab('project'); cancelForm() }}
          >
            <Icon name="folder" /> Projeto
            {countActive(localProject) > 0 && <span className="ctx-modal-badge">{countActive(localProject)}</span>}
          </button>
          <button
            className={`ctx-modal-tab${activeTab === 'global' ? ' active' : ''}`}
            onClick={() => { setActiveTab('global'); cancelForm() }}
          >
            <Icon name="globe" /> Global
            {countActive(localGlobal) > 0 && <span className="ctx-modal-badge">{countActive(localGlobal)}</span>}
          </button>
          <button
            className={`ctx-modal-tab${activeTab === 'session' ? ' active' : ''}`}
            onClick={() => { setActiveTab('session'); cancelForm() }}
            title="Contextos temporários — válidos só nesta conversa, somem ao fechar a aba"
          >
            <Icon name="zap" /> Sessão
            {countActive(localSession) > 0 && <span className="ctx-modal-badge">{countActive(localSession)}</span>}
          </button>
        </div>

        {activeTab === 'session' && (
          <p className="ctx-modal-desc" style={{ marginTop: 0, paddingTop: 0, color: 'rgb(251 146 60 / 0.8)' }}>
            <Icon name="zap" /> Contextos de sessão são temporários — somem ao fechar esta aba ou reiniciar o servidor.
          </p>
        )}

        {/* Lista de contextos */}
        <div className="ctx-modal-list">
          {currentList.length === 0 && !showForm && (
            <div className="ctx-modal-empty">
              Nenhum contexto {activeTab === 'global' ? 'global' : activeTab === 'session' ? 'de sessão' : 'para este projeto'} ainda.
            </div>
          )}

          {currentList.map((item, idx) => (
            <div key={item.id} className={`ctx-modal-item${item.enabled ? '' : ' disabled'}`}>
              <div className="ctx-modal-item-top">
                {/* Reordenar */}
                <div className="ctx-modal-reorder">
                  <button
                    className="ctx-modal-reorder-btn"
                    onClick={() => moveItem(idx, -1)}
                    disabled={idx === 0}
                    title="Mover para cima"
                  ><Icon name="chevron-up" /></button>
                  <button
                    className="ctx-modal-reorder-btn"
                    onClick={() => moveItem(idx, 1)}
                    disabled={idx === currentList.length - 1}
                    title="Mover para baixo"
                  ><Icon name="chevron-down" /></button>
                </div>

                {/* Toggle on/off */}
                <button
                  className={`ctx-toggle${item.enabled ? ' on' : ''}`}
                  onClick={() => toggleEnabled(item)}
                  title={item.enabled ? 'Desabilitar' : 'Habilitar'}
                >
                  {item.enabled ? <Icon name="dot" /> : <Icon name="dot-idle" />}
                </button>

                <div style={{ flex: 1, minWidth: 0 }}>
                  <span className="ctx-modal-item-name">{item.name || <em>sem nome</em>}</span>
                  {/* Badge de modelo */}
                  {item.model_filter && item.model_filter !== 'all' && (
                    <span className={`ctx-model-badge ${item.model_filter}`}>
                      {item.model_filter === 'claude' ? <><Icon name="diamond" />{" Claude"}</> : item.model_filter === 'codex' ? <><Icon name="circle-dot" />{" Codex"}</> : <><Icon name="sparkles" />{" Gemini"}</>}
                    </span>
                  )}
                </div>

                {/* Token count do item */}
                <span className="ctx-modal-item-tokens" title="Estimativa de tokens">
                  ~{estimateTokens(item.text).toLocaleString()} tok
                </span>

                <div className="ctx-modal-item-actions">
                  <button className="ctx-modal-btn-edit" onClick={() => openEditForm(item)} title="Editar"><Icon name="edit" /></button>
                  <button className="ctx-modal-btn-del" onClick={() => deleteItem(item)} title="Excluir"><Icon name="trash" /></button>
                </div>
              </div>
              <div className="ctx-modal-item-preview">{item.text.slice(0, 140)}{item.text.length > 140 ? '…' : ''}</div>
            </div>
          ))}

          {/* Formulário inline */}
          {showForm && (
            <div className="ctx-modal-form">
              <input
                className="ctx-modal-input"
                placeholder="Nome (ex: Stack do projeto)"
                value={form.name}
                onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                maxLength={120}
              />
              <textarea
                ref={textareaRef}
                className="ctx-modal-textarea"
                placeholder={`Descreva o contexto…\n\nVariáveis disponíveis: {{data_hoje}}, {{nome_projeto}}, {{caminho}}, {{dia_semana}}`}
                value={form.text}
                onChange={e => setForm(f => ({ ...f, text: e.target.value }))}
                rows={6}
                maxLength={20000}
              />
              {/* Char counter + token estimate */}
              <div className="ctx-form-meta">
                <span className={`ctx-form-counter${formWarn ? ' warn' : ''}`}>
                  {formChars.toLocaleString()} / 20.000 chars · ~{formTokens.toLocaleString()} tokens
                  {formWarn && <span style={{ marginLeft: 6 }}><Icon name="warn" /> contexto longo</span>}
                </span>
                {/* Filtro de modelo */}
                <select
                  className="ctx-model-select"
                  value={form.model_filter}
                  onChange={e => setForm(f => ({ ...f, model_filter: e.target.value }))}
                  title="Aplicar apenas para este modelo"
                >
                  <option value="all">Todos os modelos</option>
                  <option value="claude">Só Claude</option>
                  <option value="codex">Só Codex</option>
                  <option value="gemini">Só Gemini</option>
                </select>
              </div>
              <div className="ctx-modal-form-actions">
                <button className="ctx-modal-btn-cancel" onClick={cancelForm} disabled={saving}>Cancelar</button>
                <button
                  className="ctx-modal-btn-save"
                  onClick={saveForm}
                  disabled={saving || !form.text.trim()}
                >
                  {saving ? 'Salvando…' : editingId ? 'Atualizar' : 'Adicionar'}
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Rodapé: novo + importar/exportar */}
        <div className="ctx-modal-footer">
          {!showForm && (
            <button className="ctx-modal-btn-new" onClick={openNewForm}>
              ＋ Novo contexto {activeTab === 'global' ? 'global' : activeTab === 'session' ? 'de sessão' : 'do projeto'}
            </button>
          )}
          <div className="ctx-modal-io">
            <button
              className="ctx-modal-btn-io"
              onClick={exportContexts}
              title="Exportar contextos como JSON"
              disabled={currentList.length === 0}
            >
              <Icon name="arrow-up" /> Exportar
            </button>
            <button
              className="ctx-modal-btn-io"
              onClick={() => importRef.current?.click()}
              title="Importar contextos de um JSON"
            >
              <Icon name="arrow-down" /> Importar
            </button>
            <input ref={importRef} type="file" accept=".json" style={{ display: 'none' }} onChange={importContexts} />
          </div>
        </div>
      </div>
    </div>
  )
}
