import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import ClaudeLoginPanel from '../chat/ClaudeLoginPanel'
import CodexLoginPanel from '../chat/CodexLoginPanel'
import ModelsPanel from '../chat/ModelsPanel'
import useAskTabName from '../../hooks/useAskTabName'
import ProjectRootsPanel from '../ProjectRootsPanel'
import AccountPanel from '../AccountPanel'
import UpdatePanel from '../UpdatePanel'
import DevicesPanel from '../DevicesPanel'
import DiagnosticsPanel from '../DiagnosticsPanel'
import useUpdate from '../../hooks/useUpdate'
import { getWrapNames, setWrapNames } from '../../utils/names'

/** Atalhos no topo: Atualizações (com ponto quando há versão nova) e Claude Code. */
function SettingsJumpBar() {
  const { st } = useUpdate({ poll: true })
  const novo = !!(st && st.supported && st.local !== false && st.available)
  const go = (id) => () => {
    const el = document.getElementById(id)
    if (el && el.scrollIntoView) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  const chip = { padding: '8px 14px', borderRadius: 999, border: '1px solid var(--border, var(--z700))',
    background: 'var(--card)', color: 'inherit', fontSize: 13, cursor: 'pointer', fontWeight: 600 }
  return (
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
      <button style={chip} onClick={go('settings-updates')}>
        🔄 Atualizações{novo ? ` — ${st.available.version} disponível` : ''}
        {novo && <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: '#3b82f6', marginLeft: 6 }} />}
      </button>
      <button style={chip} onClick={go('settings-claude-auth')}>🔑 Claude Code / login</button>
    </div>
  )
}

// ── Abas: perguntar o nome ao abrir aba nova (por dispositivo) ───────────
function TabNamePrefPanel() {
  const [ask, setAsk] = useAskTabName()
  return (
    <div style={{ background: 'var(--card)', padding: 16, borderRadius: 12 }} id="settings-tabs">
      <h3 style={{ margin: '0 0 10px 0' }}>Abas</h3>
      <label style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 14, cursor: 'pointer' }}>
        <input type="checkbox" checked={ask} onChange={e => setAsk(e.target.checked)} />
        Perguntar o nome ao abrir uma aba nova
      </label>
      <small style={{ display: 'block', color: 'var(--muted)', marginTop: 6 }}>
        Vale só neste aparelho. Se você tocou em &quot;Não perguntar&quot;, marque aqui para voltar a ver o modal de nome.
        Duplicar e renomear sempre mostram o modal.
      </small>
    </div>
  )
}

// ── Tamanho de fonte das mensagens ────────────────────────────────────────
const FONT_KEY   = 'chatFontSize'
const FONT_MIN   = 12
const FONT_MAX   = 22
const FONT_DEF   = 15

function loadFontSize() {
  try { const v = Number(localStorage.getItem(FONT_KEY)); return v >= FONT_MIN && v <= FONT_MAX ? v : FONT_DEF } catch { return FONT_DEF }
}
function applyFontSize(px) {
  document.documentElement.style.setProperty('--msg-font-size', px + 'px')
  try { localStorage.setItem(FONT_KEY, String(px)) } catch {}
}

const defaultCfg = {
  backend: 'claude',
  auto_aprovar: 'perguntar',
  ntfy_topic: '',
  ntfy_server: '',
  notify_on_permission: false,
  notify_on_done: false,
  avoid_bg_default: false,
  lazy_start: true,
  idle_suspend_minutes: 30,
  project_folders: '',
  scan_roots: '',
  quick_prompts: '',
  gemini_api_key: '',
  gemini_model: 'gemini-2.0-flash',
  codex_model: '',
  max_attachment_mb: 50,
  attachments_cleanup_days: 0,
  attachments_max_project_mb: 0,
  history_max_items_per_tab: 0,
}

const CODEX_MODELS_FALLBACK = [
  { value: '',              label: 'Padrão da conta (recomendado)' },
  { value: 'o3',            label: 'o3 — Raciocínio mais poderoso' },
  { value: 'o4-mini',       label: 'o4-mini — Raciocínio rápido' },
  { value: 'o1',            label: 'o1 — Raciocínio avançado' },
  { value: 'o1-mini',       label: 'o1-mini — Raciocínio compacto' },
  { value: 'gpt-4.1',       label: 'GPT-4.1 — 1M ctx' },
  { value: 'gpt-4.1-mini',  label: 'GPT-4.1 mini — Econômico' },
  { value: 'gpt-4o',        label: 'GPT-4o — Multimodal rápido' },
  { value: 'gpt-4o-mini',   label: 'GPT-4o mini — Multimodal econômico' },
  { value: 'gpt-4-turbo',   label: 'GPT-4 Turbo — Legado' },
  { value: 'gpt-3.5-turbo', label: 'GPT-3.5 Turbo — Muito rápido, legado' },
]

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
  const [fontSize, setFontSize] = useState(loadFontSize)
  const [wrapNames, setWrapNamesState] = useState(getWrapNames)

  const onFontChange = useCallback((px) => {
    setFontSize(px)
    applyFontSize(px)
  }, [])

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

        <SettingsJumpBar />
        <AccountPanel />
        <DevicesPanel />
        <UpdatePanel />
        <DiagnosticsPanel />
        <ClaudeLoginPanel />
        <CodexLoginPanel />
        <ModelsPanel />
        <TabNamePrefPanel />

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Inteligência Artificial (Backend)</h3>
          <label>
            <input type="radio" name="cfg_backend" value="claude" checked={cfg.backend === 'claude'} onChange={() => set('backend', 'claude')} />
            {' '}Claude SDK (Local CLI)
          </label><br />
          <label>
            <input type="radio" name="cfg_backend" value="codex" checked={cfg.backend === 'codex'} onChange={() => set('backend', 'codex')} />
            {' '}Codex SDK (login do ChatGPT)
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
          {cfg.backend === 'codex' && (
            <div style={{ marginTop: '10px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Modelo OpenAI/Codex:</label>
              <select
                className="txt"
                style={{ padding: '10px', fontSize: '15px' }}
                value={cfg.codex_model || ''}
                onChange={e => set('codex_model', e.target.value)}
              >
                {CODEX_MODELS_FALLBACK.map(m => (
                  <option key={m.value} value={m.value}>{m.label}</option>
                ))}
              </select>
              <small style={{ color: 'var(--muted)' }}>Veja os IDs completos na seção &quot;Modelos Disponíveis&quot; acima.</small>
            </div>
          )}
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Segurança</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Auto-Aprovar (Claude e Codex):</label>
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
          <label style={{ display: 'block', marginTop: 10, fontSize: 14 }}>
            <input
              type="checkbox"
              data-testid="avoid-bg-default"
              checked={!!cfg.avoid_bg_default}
              onChange={e => set('avoid_bg_default', e.target.checked)}
            />
            {' '}Evitar tarefas em segundo plano
          </label>
          <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 4 }}>
            O Claude roda os comandos em primeiro plano e mostra a saída, a menos que você peça o contrário. Cada aba pode mudar isso no menu ⋯. Vale para abas abertas a partir de agora.
          </div>
          <h4 style={{ margin: '14px 0 6px 0', fontSize: 14 }}>Memória e processos</h4>
          <label style={{ display: 'block', fontSize: 14 }}>
            <input
              type="checkbox"
              data-testid="lazy-start"
              checked={cfg.lazy_start !== false}
              onChange={e => set('lazy_start', e.target.checked)}
            />
            {' '}Iniciar o Claude só quando a aba for usada
          </label>
          <div style={{ fontSize: 11, color: 'var(--muted)', margin: '4px 0 10px' }}>
            Ao reabrir o Órbita, as abas aparecem na hora, mas o processo do Claude Code só sobe quando você envia a primeira mensagem ou abre a aba. Economiza memória com muitas abas.
          </div>
          <label style={{ fontSize: 14 }}>
            Suspender abas ociosas após{' '}
            <input
              className="txt"
              data-testid="idle-suspend-minutes"
              type="number" min="0" max="1440"
              style={{ width: 80, padding: '6px 8px', fontSize: 14, display: 'inline-block' }}
              value={cfg.idle_suspend_minutes ?? 30}
              onChange={e => set('idle_suspend_minutes', Math.max(0, Math.min(1440, Number(e.target.value) || 0)))}
            />
            {' '}min
          </label>
          <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 4 }}>
            O processo de uma aba parada é encerrado e volta sozinho (retomando a mesma conversa) quando você mandar uma mensagem. 0 = nunca suspender. Abas trabalhando, com tarefa em segundo plano ou esperando permissão nunca são suspensas.
          </div>
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Anexos</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Tamanho máximo por arquivo (MB):</label>
          <input
            className="txt"
            type="number" min="1" max="500"
            style={{ padding: '10px', fontSize: '14px', marginBottom: '10px' }}
            value={cfg.max_attachment_mb}
            onChange={e => set('max_attachment_mb', Number(e.target.value) || 50)}
          />
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>
            Apagar anexos com mais de (dias) — 0 = desligado:
          </label>
          <input
            className="txt"
            type="number" min="0" max="3650"
            style={{ padding: '10px', fontSize: '14px', marginBottom: '10px' }}
            value={cfg.attachments_cleanup_days}
            onChange={e => set('attachments_cleanup_days', Number(e.target.value) || 0)}
          />
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>
            Teto de anexos por projeto (MB) — 0 = desligado:
          </label>
          <input
            className="txt"
            type="number" min="0" max="10000"
            style={{ padding: '10px', fontSize: '14px' }}
            value={cfg.attachments_max_project_mb}
            onChange={e => set('attachments_max_project_mb', Number(e.target.value) || 0)}
          />
          <p style={{ fontSize: '12px', color: 'var(--muted)', margin: '8px 0 0 0' }}>
            Só apaga dentro de <code>.orbita/attachments</code>. Nunca remove arquivos que o
            Claude já copiou para o projeto.
          </p>
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Histórico</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>
            Máx. de mensagens guardadas por aba — 0 = ilimitado:
          </label>
          <input
            className="txt"
            type="number" min="0" max="100000"
            style={{ padding: '10px', fontSize: '14px' }}
            value={cfg.history_max_items_per_tab}
            onChange={e => set('history_max_items_per_tab', Number(e.target.value) || 0)}
          />
          <p style={{ fontSize: '12px', color: 'var(--muted)', margin: '8px 0 0 0' }}>
            Ao exceder, mantém sempre o <b>📌 pedido original</b> + marcadores de compactação +
            as últimas N mensagens. Nunca apaga a primeira mensagem.
          </p>
        </div>

        <ProjectRootsPanel />

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Projetos fixos</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)' }}>Pastas específicas (uma por linha):</label>
          <textarea
            className="txt"
            style={{ height: '100px', padding: '10px', fontSize: '14px', fontFamily: 'monospace', marginBottom: '10px', resize: 'vertical' }}
            value={cfg.project_folders}
            onChange={e => set('project_folders', e.target.value)}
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
          <h3 style={{ margin: '0 0 12px 0' }}>Aparência</h3>
          <label style={{ fontSize: '14px', color: 'var(--muted)', display: 'block', marginBottom: '8px' }}>
            Tamanho da fonte das mensagens: <strong>{fontSize}px</strong>
          </label>
          <input
            type="range"
            min={FONT_MIN}
            max={FONT_MAX}
            step={1}
            value={fontSize}
            onChange={e => onFontChange(Number(e.target.value))}
            style={{ width: '100%', accentColor: 'var(--blue)' }}
          />
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', color: 'var(--muted)', marginTop: '4px' }}>
            <span>A ({FONT_MIN}px)</span>
            <button
              onClick={() => onFontChange(FONT_DEF)}
              style={{ fontSize: '12px', padding: '2px 8px', background: 'var(--gray)', color: 'var(--fg)', borderRadius: '6px', border: 'none', cursor: 'pointer' }}
            >Padrão</button>
            <span>A ({FONT_MAX}px)</span>
          </div>
          <label data-testid="wrap-names" style={{ display: 'flex', alignItems: 'flex-start', gap: '10px', marginTop: '14px', fontSize: '14px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={wrapNames}
              onChange={e => { setWrapNamesState(e.target.checked); setWrapNames(e.target.checked) }}
              style={{ marginTop: '3px', accentColor: 'var(--blue)' }}
            />
            <span>
              Quebrar nomes longos em 2 linhas
              <span style={{ display: 'block', fontSize: '12px', color: 'var(--muted)' }}>
                Nas abas e projetos da barra lateral e da tela Projetos. Desligado: o nome é encurtado mantendo o começo e o fim (o nome completo aparece ao passar o mouse ou no toque longo).
              </span>
            </span>
          </label>
          <div style={{ marginTop: '12px', padding: '10px', background: 'var(--card2)', borderRadius: '8px', fontSize: fontSize + 'px', lineHeight: 1.5 }}>
            Prévia: O Claude vai implementar a funcionalidade.
          </div>
        </div>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
          <h3 style={{ margin: '0 0 12px 0' }}>Aplicação</h3>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              onClick={async () => {
                if (!window.confirm('Reiniciar o servidor?')) return
                await api('/api/restart')
              }}
              style={{ flex: 1, padding: '14px', fontSize: '15px', background: 'var(--blue-dim)', border: '1px solid #3b82f6', color: 'var(--t-blue2)', borderRadius: '10px', cursor: 'pointer' }}
            >
              🔄 Reiniciar
            </button>
            <button
              onClick={async () => {
                if (!window.confirm('Desligar o servidor?')) return
                await api('/api/shutdown')
              }}
              style={{ flex: 1, padding: '14px', fontSize: '15px', background: 'var(--red-dim)', border: '1px solid #ef4444', color: 'var(--t-red2)', borderRadius: '10px', cursor: 'pointer' }}
            >
              ⛔ Desligar
            </button>
          </div>
        </div>

        <button
          onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'image_gen' })}
          style={{ background: '#7c3aed', padding: '14px', fontSize: '16px', width: '100%', borderRadius: 12 }}
        >
          🎨 Gerar Imagem com DALL-E / GPT Image
        </button>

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
