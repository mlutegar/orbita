import React, { useState, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'

const defaultCfg = {
  backend: 'claude',
  auto_aprovar: 'perguntar',
  ntfy_topic: '',
  ntfy_server: '',
  notify_on_permission: false,
  notify_on_done: false,
  project_folders: '',
  scan_roots: '',
  quick_prompts: '',
  gemini_api_key: '',
  gemini_model: 'gemini-2.0-flash',
}

const GEMINI_MODELS = [
  { value: 'gemini-2.0-flash',         label: 'Gemini 2.0 Flash (rápido, recomendado)' },
  { value: 'gemini-2.0-flash-thinking', label: 'Gemini 2.0 Flash Thinking (raciocínio)' },
  { value: 'gemini-2.5-flash',          label: 'Gemini 2.5 Flash' },
  { value: 'gemini-2.5-pro',            label: 'Gemini 2.5 Pro (mais capaz)' },
  { value: 'gemini-1.5-pro',            label: 'Gemini 1.5 Pro' },
  { value: 'gemini-1.5-flash',          label: 'Gemini 1.5 Flash' },
]

export default function SettingsScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const [cfg, setCfg] = useState(defaultCfg)
  const [saveLabel, setSaveLabel] = useState('💾 Salvar Configurações')

  useEffect(() => {
    if (active) {
      apiFetch('/api/config').then(r => r.json()).then(data => {
        setCfg({ ...defaultCfg, ...data })
      })
    }
  }, [active])

  function closeSettings() {
    if (activeKey && tabs[activeKey]) {
      dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    } else {
      dispatch({ type: 'SET_SCREEN', screen: 'picker' })
    }
  }

  async function saveSettings() {
    setSaveLabel('Salvando...')
    await api('/api/config', cfg)
    setSaveLabel('✓ Salvo!')
    setTimeout(() => setSaveLabel('💾 Salvar Configurações'), 2000)
    // reload projects
    apiFetch('/api/projects').then(r => r.json()).then(d => {
      dispatch({ type: 'SET_FOLDERS', folders: d.folders })
      dispatch({ type: 'SET_QUICK_PROMPTS', quickPrompts: d.quick || [] })
    })
  }

  function set(key, val) {
    setCfg(c => ({ ...c, [key]: val }))
  }

  return (
    <div className={'scr' + (active ? ' on' : '')} id="settings">
      <div className="top">
        <button onClick={closeSettings}>‹ Voltar</button>
        <div className="title">Configurações</div>
      </div>
      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: '16px' }}>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Inteligência Artificial (Backend)</h3>
          <label>
            <input type="radio" name="cfg_backend" value="claude" checked={cfg.backend === 'claude'} onChange={() => set('backend', 'claude')} />
            {' '}Claude SDK (Local CLI)
          </label><br />
          <label>
            <input type="radio" name="cfg_backend" value="antigravity" checked={cfg.backend === 'antigravity'} onChange={() => set('backend', 'antigravity')} />
            {' '}Antigravity SDK (Gemini)
          </label><br />
          {cfg.backend === 'antigravity' && (
            <div style={{ marginTop: '10px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Gemini API Key:</label>
              <input
                className="txt"
                type="password"
                style={{ padding: '10px', fontSize: '15px' }}
                placeholder="AIzaSy..."
                value={cfg.gemini_api_key}
                onChange={e => set('gemini_api_key', e.target.value)}
              />
              <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Modelo Gemini:</label>
              <select
                className="txt"
                style={{ padding: '10px', fontSize: '15px' }}
                value={cfg.gemini_model}
                onChange={e => set('gemini_model', e.target.value)}
              >
                {GEMINI_MODELS.map(m => (
                  <option key={m.value} value={m.value}>{m.label}</option>
                ))}
              </select>
            </div>
          )}
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Segurança</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Auto-Aprovar (Claude SDK):</label>
          <select
            className="txt"
            style={{ padding: '10px', fontSize: '15px', marginTop: '5px' }}
            value={cfg.auto_aprovar}
            onChange={e => set('auto_aprovar', e.target.value)}
          >
            <option value="perguntar">Perguntar tudo (mais seguro)</option>
            <option value="edicoes">Apenas edições de arquivo</option>
            <option value="tudo">Aprovar tudo (rápido)</option>
          </select>
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Notificações Push (NTFY)</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Tópico NTFY:</label>
          <input
            className="txt"
            style={{ padding: '10px', fontSize: '15px', marginBottom: '10px' }}
            value={cfg.ntfy_topic}
            onChange={e => set('ntfy_topic', e.target.value)}
          />
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Servidor NTFY:</label>
          <input
            className="txt"
            style={{ padding: '10px', fontSize: '15px', marginBottom: '10px' }}
            value={cfg.ntfy_server}
            onChange={e => set('ntfy_server', e.target.value)}
          />
          <label>
            <input
              type="checkbox"
              checked={cfg.notify_on_permission}
              onChange={e => set('notify_on_permission', e.target.checked)}
            />
            {' '}Notificar Permissões (Aprovar/Negar)
          </label><br />
          <label>
            <input
              type="checkbox"
              checked={cfg.notify_on_done}
              onChange={e => set('notify_on_done', e.target.checked)}
            />
            {' '}Notificar Resposta Concluída
          </label>
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Projetos</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Pastas específicas (uma por linha):</label>
          <textarea
            className="txt"
            style={{ height: '100px', padding: '10px', fontSize: '14px', fontFamily: 'monospace', marginBottom: '10px', resize: 'vertical' }}
            value={cfg.project_folders}
            onChange={e => set('project_folders', e.target.value)}
          />
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Pastas para buscar (uma por linha):</label>
          <textarea
            className="txt"
            style={{ height: '100px', padding: '10px', fontSize: '14px', fontFamily: 'monospace', resize: 'vertical' }}
            value={cfg.scan_roots}
            onChange={e => set('scan_roots', e.target.value)}
          />
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Quick Prompts</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Um prompt por linha:</label>
          <textarea
            className="txt"
            style={{ height: '150px', padding: '10px', fontSize: '14px', resize: 'vertical' }}
            value={cfg.quick_prompts}
            onChange={e => set('quick_prompts', e.target.value)}
          />
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 12px 0' }}>Aplicação</h3>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              onClick={async () => {
                if (!window.confirm('Reiniciar o servidor?')) return
                await api('/api/restart')
              }}
              style={{ flex: 1, padding: '14px', fontSize: '15px', background: '#1e3a5f', border: '1px solid #3b82f6', color: '#93c5fd', borderRadius: '10px', cursor: 'pointer' }}
            >
              🔄 Reiniciar
            </button>
            <button
              onClick={async () => {
                if (!window.confirm('Desligar o servidor?')) return
                await api('/api/shutdown')
              }}
              style={{ flex: 1, padding: '14px', fontSize: '15px', background: '#3b0f0f', border: '1px solid #ef4444', color: '#fca5a5', borderRadius: '10px', cursor: 'pointer' }}
            >
              ⛔ Desligar
            </button>
          </div>
        </div>

        <button
          onClick={saveSettings}
          style={{ background: 'var(--green)', padding: '16px', fontSize: '18px', width: '100%' }}
        >
          {saveLabel}
        </button>
      </div>
    </div>
  )
}
