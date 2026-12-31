import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import ClaudeLoginPanel from '../chat/ClaudeLoginPanel'
import CodexLoginPanel from '../chat/CodexLoginPanel'
import ModelsPanel from '../chat/ModelsPanel'
import useAskTabName from '../../hooks/useAskTabName'
import useHideEmptyGroups from '../../hooks/useHideEmptyGroups'
import useOpsDetail from '../../hooks/useOpsDetail'
import { OPS_MODE_LABEL, OPS_MODES } from '../../utils/opsGroups'
import useGroupByProject from '../../hooks/useGroupByProject'
import ProjectRootsPanel from '../ProjectRootsPanel'
import AccountPanel from '../AccountPanel'
import AudioPanel from '../AudioPanel'
import UpdatePanel from '../UpdatePanel'
import DevicesPanel from '../DevicesPanel'
import TailscaleConnect from '../TailscaleConnect'
import TailscaleHttps from '../TailscaleHttps'
import ObrainSettings from '../obrain/ObrainSettings'
import '../obrain/obrain.css'
import DuplicateTabsPanel from '../DuplicateTabsPanel'
import { AdminUsersPanel, AdminSignupPanel, AdminGatewayPanel } from '../AdminPanels'
import TelegramPanel from '../TelegramPanel'
import DiagnosticsPanel from '../DiagnosticsPanel'
import ExecIncidentsPanel from '../ExecIncidentsPanel'
import ClaudeRuntimePanel from '../ClaudeRuntimePanel'
import QuickPromptsPanel from '../QuickPromptsPanel'
import useIsMobile from '../../hooks/useIsMobile'
import { useUiActions } from '../../context/UiActionsContext'
import { useAuthContext } from '../../context/AuthContext'
import { Card, Row, Toggle, Select, Field } from '../settings/ui'
import StartPrefCard from '../settings/StartPrefCard'
import useUpdate from '../../hooks/useUpdate'
import { getWrapNames, setWrapNames } from '../../utils/names'
import Icon from '../Icon'

// ── Abas: perguntar o nome ao abrir aba nova (por dispositivo) ───────────
function TabNamePrefPanel() {
  const [ask, setAsk] = useAskTabName()
  return (
    <Card icon="tag" title="Nome da aba" desc="Vale só neste aparelho. Duplicar e renomear sempre mostram o modal de nome." id="settings-tabs">
      <Toggle checked={ask} onChange={setAsk} testId="ask-tab-name"
        label="Perguntar o nome ao abrir uma aba nova"
        desc="Se você tocou em “Não perguntar”, ligue aqui para voltar a ver o modal." />
    </Card>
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


const SECTIONS = [
  { id: 'geral', icon: <Icon name="settings" />, label: 'Geral' },
  { id: 'aparencia', icon: <Icon name="palette" />, label: 'Aparência' },
  { id: 'modelos', icon: <Icon name="brain" />, label: 'Modelos' },
  { id: 'abas', icon: <Icon name="layers" />, label: 'Abas' },
  { id: 'audio', icon: <Icon name="mic" />, label: 'Áudio e transcrição' },
  { id: 'quickprompts', icon: <Icon name="zap" />, label: 'Quick Prompts' },
  { id: 'projetos', icon: <Icon name="folder" />, label: 'Projetos' },
  { id: 'atualizacoes', icon: <Icon name="refresh" />, label: 'Atualizações' },
  { id: 'notificacoes', icon: <Icon name="bell" />, label: 'Notificações' },
  { id: 'telegram', icon: <Icon name="send" />, label: 'Telegram' },
  { id: 'memoria', icon: <Icon name="drive" />, label: 'Memória e processos' },
  { id: 'diagnostico', icon: <Icon name="stethoscope" />, label: 'Diagnóstico' },
  { id: 'conta', icon: <Icon name="user" />, label: 'Conta', needsAuth: true },
  { id: 'dispositivos', icon: <Icon name="phone" />, label: 'Dispositivos', needsAuth: true },
  { id: 'tailscale', icon: <Icon name="link" />, label: 'Tailscale Connect' },
  { id: 'obrain', icon: <Icon name="brain" />, label: 'Órbita Brain' },
  // P56: grupo "Administração" (só admin; o backend continua respondendo 403 aos demais)
  { id: 'admin-usuarios', icon: <Icon name="users" />, label: 'Usuários', needsAdmin: true },
  { id: 'admin-cadastro', icon: <Icon name="user" />, label: 'Cadastro', needsAdmin: true },
  { id: 'admin-gateway', icon: <Icon name="lock" />, label: 'Acesso do gateway', needsAdmin: true },
]
const CFG_SECTIONS = ['geral', 'abas', 'projetos', 'notificacoes', 'memoria']   // têm campos do /api/config

export default function SettingsScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const isMobile = useIsMobile()
  const byProject = useGroupByProject()
  const hideEmpty = useHideEmptyGroups()
  const opsDetail = useOpsDetail()
  const { invoke } = useUiActions()
  const { user, dbEnabled } = useAuthContext()
  const { st: upd } = useUpdate({ poll: true })
  const novo = !!(upd && upd.supported && upd.local !== false && upd.available)
  const isAdmin = !!(dbEnabled && user?.is_admin)
  const sections = SECTIONS.filter(x => (!x.needsAuth || (dbEnabled && user)) && (!x.needsAdmin || isAdmin))
  // celular: null = lista de seções; PC: sempre uma seção aberta
  const [section, setSection] = useState(null)
  const current = (section && sections.some(x => x.id === section)) ? section : (isMobile ? null : 'geral')
  // Atalhos externos (ex.: bandeja > nova versão) abrem uma seção direto.
  useEffect(() => {
    const h = e => setSection(e.detail)
    window.addEventListener('orbita-settings-section', h)
    return () => window.removeEventListener('orbita-settings-section', h)
  }, [])

  const [cfg, setCfg] = useState(defaultCfg)
  const [saveLabel, setSaveLabel] = useState('Salvar')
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
  // Voltar: no celular, dentro de uma seção volta para a lista; na lista sai das Configurações.
  function back() {
    if (isMobile && section) setSection(null)
    else closeSettings()
  }

  async function saveSettings() {
    setSaveLabel('Salvando...')
    await api('/api/config', cfg)
    setSaveLabel('Salvo!')
    setTimeout(() => setSaveLabel('Salvar'), 2000)
    apiFetch('/api/projects').then(r => r.json()).then(d => {
      dispatch({ type: 'SET_FOLDERS', folders: d.folders })
      dispatch({ type: 'SET_QUICK_PROMPTS', quickPrompts: d.quick || [] })
    })
  }

  function set(key, val) {
    setCfg(c => ({ ...c, [key]: val }))
  }

  async function appAction(kind) {
    const restart = kind === 'restart'
    const ok = await invoke('confirm', {
      title: restart ? 'Reiniciar o servidor?' : 'Desligar o servidor?',
      message: restart ? 'O Órbita reinicia e reconecta sozinho.' : 'O Órbita para de responder até ser aberto de novo.',
      confirmLabel: restart ? 'Reiniciar' : 'Desligar', danger: true,
    })
    if (ok) await api(restart ? '/api/restart' : '/api/shutdown')
  }

  const saveBar = CFG_SECTIONS.includes(current) && (
    <button className="st-btn st-btn--save" data-testid="settings-save" onClick={saveSettings}>{saveLabel}</button>
  )
  const title = sections.find(x => x.id === current)?.label || 'Configurações'

  function renderSection() {
    switch (current) {
      case 'geral': return (
        <>
          <StartPrefCard />
          <Card icon="brain" title="Inteligência Artificial" desc="Qual motor responde nas abas novas.">
            <Select testId="cfg-backend" label="Backend" value={cfg.backend} onChange={v => set('backend', v)} options={[
              { value: 'claude', label: 'Claude SDK (Claude Code local)' },
              { value: 'codex', label: 'Codex SDK (login do ChatGPT)' },
              { value: 'antigravity', label: 'Antigravity SDK (Gemini)' },
            ]} />
            {cfg.backend === 'antigravity' && (
              <>
                <Field label="Gemini API Key">
                  <input className="txt" type="password" placeholder="AIzaSy..." value={cfg.gemini_api_key}
                    onChange={e => set('gemini_api_key', e.target.value)} />
                </Field>
                <Field label="Modelo Gemini">
                  <Select label="Modelo Gemini" value={cfg.gemini_model} onChange={v => set('gemini_model', v)} options={GEMINI_MODELS} />
                </Field>
              </>
            )}
            {cfg.backend === 'codex' && (
              <Field label="Modelo OpenAI/Codex" hint="Veja os IDs completos na seção Modelos.">
                <Select label="Modelo Codex" value={cfg.codex_model || ''} onChange={v => set('codex_model', v)} options={CODEX_MODELS_FALLBACK} />
              </Field>
            )}
          </Card>
          <Card icon="lock" title="Segurança" desc="O que o Claude pode fazer sem perguntar.">
            <Select label="Auto-aprovar (Claude e Codex)" value={cfg.auto_aprovar} onChange={v => set('auto_aprovar', v)} options={[
              { value: 'perguntar', label: 'Perguntar tudo (mais seguro)' },
              { value: 'edicoes', label: 'Apenas edições de arquivo' },
              { value: 'tudo', label: 'Aprovar tudo (rápido)' },
            ]} />
          </Card>
          <ClaudeLoginPanel />
          <CodexLoginPanel />
          <Card icon="clip" title="Anexos" desc="Só apaga dentro de .orbita/attachments; nunca remove arquivos que o Claude já copiou para o projeto.">
            <Field label="Tamanho máximo por arquivo (MB)">
              <input className="txt" type="number" min="1" max="500" value={cfg.max_attachment_mb}
                onChange={e => set('max_attachment_mb', Number(e.target.value) || 50)} />
            </Field>
            <Field label="Apagar anexos com mais de (dias) — 0 = desligado">
              <input className="txt" type="number" min="0" max="3650" value={cfg.attachments_cleanup_days}
                onChange={e => set('attachments_cleanup_days', Number(e.target.value) || 0)} />
            </Field>
            <Field label="Teto de anexos por projeto (MB) — 0 = desligado">
              <input className="txt" type="number" min="0" max="10000" value={cfg.attachments_max_project_mb}
                onChange={e => set('attachments_max_project_mb', Number(e.target.value) || 0)} />
            </Field>
          </Card>
          <Card icon="scroll" title="Histórico" desc="Ao exceder, mantém o pedido original, os marcadores de compactação e as últimas mensagens.">
            <Field label="Máx. de mensagens guardadas por aba — 0 = ilimitado">
              <input className="txt" type="number" min="0" max="100000" value={cfg.history_max_items_per_tab}
                onChange={e => set('history_max_items_per_tab', Number(e.target.value) || 0)} />
            </Field>
          </Card>
          <Card icon="palette" title="Gerar imagem" desc="Cria imagens com DALL-E / GPT Image.">
            <button className="st-btn" onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'image_gen' })}><Icon name="palette" /> Abrir gerador de imagens</button>
          </Card>
          <Card danger title="Aplicação" desc="Ações que interrompem o servidor. Pedem confirmação, mas pense antes.">
            <div className="st-actions" style={{ marginTop: 0 }}>
              <button className="st-btn st-btn--danger" onClick={() => appAction('restart')}><Icon name="refresh" /> Reiniciar</button>
              <button className="st-btn st-btn--danger" onClick={() => appAction('shutdown')}><Icon name="blocked" /> Desligar</button>
            </div>
          </Card>
        </>
      )
      case 'aparencia': return (
        <Card icon="chat" title="Mensagens e nomes" desc="Vale só neste aparelho.">
          <Row label={<>Tamanho da fonte das mensagens: <strong>{fontSize}px</strong></>} stack>
            <input type="range" min={FONT_MIN} max={FONT_MAX} step={1} value={fontSize}
              onChange={e => onFontChange(Number(e.target.value))} style={{ width: '100%', accentColor: 'var(--blue)' }} />
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12, color: 'var(--muted)', marginTop: 4 }}>
              <span>A ({FONT_MIN}px)</span>
              <button className="st-btn st-btn--sm" onClick={() => onFontChange(FONT_DEF)}>Padrão</button>
              <span>A ({FONT_MAX}px)</span>
            </div>
          </Row>
          <Toggle testId="wrap-names" checked={wrapNames}
            onChange={v => { setWrapNamesState(v); setWrapNames(v) }}
            label="Quebrar nomes longos em 2 linhas"
            desc="Nas abas e projetos da barra lateral e da tela Projetos. Desligado: o nome é encurtado mantendo o começo e o fim." />
          <Row label="Detalhes das operações no chat" stack
            desc="Comandos, ferramentas e tarefas em segundo plano entre as respostas do Claude. Recolhido: uma linha por trecho. Expandido: tudo aberto. Oculto: some do chat e fica só no painel Em segundo plano. Vale só neste aparelho.">
            <Select testId="ops-detail" label="Detalhes das operações no chat" value={opsDetail.mode} onChange={opsDetail.setMode}
              options={OPS_MODES.map(v => ({ value: v, label: OPS_MODE_LABEL[v] }))} />
          </Row>
          <div style={{ marginTop: 12, padding: 10, background: 'var(--card2)', borderRadius: 8, fontSize: fontSize + 'px', lineHeight: 1.5 }}>
            Prévia: O Claude vai implementar a funcionalidade.
          </div>
        </Card>
      )
      case 'modelos': return <ModelsPanel />
      case 'audio': return <AudioPanel />
      case 'quickprompts': return <QuickPromptsPanel />
      case 'abas': return (
        <>
          <Card icon="layers" title="Agrupamento" desc="Vale só neste aparelho." id="settings-group-by-project">
            <Toggle testId="group-by-project" checked={byProject.on} onChange={byProject.setOn}
              label="Agrupar abas do mesmo projeto automaticamente"
              desc="A sidebar, o menu do celular e a Visão Geral mostram uma seção por projeto, com contagem, abas trabalhando, segundo plano e custo somado. As abas que estão num grupo criado por você continuam nesse grupo." />
            <Toggle testId="hide-empty-groups" checked={hideEmpty.on} onChange={hideEmpty.setOn}
              label="Ocultar grupos vazios"
              desc="Esconde da lista os grupos sem nenhuma aba aberta. Eles não são apagados: continuam nos menus de mover aba e voltam a aparecer quando ganharem uma aba. Desligado por padrão." />
          </Card>
          <TabNamePrefPanel />
          <DuplicateTabsPanel />
          <Card icon="settings" title="Tarefas em segundo plano" desc="Cada aba pode mudar isso no menu ⋯. Vale para abas abertas a partir de agora.">
            <Toggle testId="avoid-bg-default" checked={!!cfg.avoid_bg_default} onChange={v => set('avoid_bg_default', v)}
              label="Evitar tarefas em segundo plano"
              desc="O Claude roda os comandos em primeiro plano e mostra a saída, a menos que você peça o contrário." />
          </Card>
        </>
      )
      case 'projetos': return (
        <>
          <ProjectRootsPanel />
          <Card icon="folder" title="Projetos fixos" desc="Pastas específicas que sempre aparecem na tela Projetos. Uma por linha.">
            <textarea className="txt" style={{ height: 100, padding: 10, fontSize: 14, fontFamily: 'monospace', resize: 'vertical', width: '100%', boxSizing: 'border-box' }}
              value={cfg.project_folders} onChange={e => set('project_folders', e.target.value)} />
          </Card>
        </>
      )
      case 'atualizacoes': return <UpdatePanel />
      case 'notificacoes': return (
        <Card icon="bell" title="Notificações push (NTFY)" desc="Avisos no celular quando o Claude precisa de você ou termina.">
          <Field label="Tópico NTFY"><input className="txt" value={cfg.ntfy_topic} onChange={e => set('ntfy_topic', e.target.value)} /></Field>
          <Field label="Servidor NTFY"><input className="txt" value={cfg.ntfy_server} onChange={e => set('ntfy_server', e.target.value)} /></Field>
          <div style={{ height: 6 }} />
          <Toggle checked={cfg.notify_on_permission} onChange={v => set('notify_on_permission', v)} label="Notificar permissões (aprovar/negar)" />
          <Toggle checked={cfg.notify_on_done} onChange={v => set('notify_on_done', v)} label="Notificar resposta concluída" />
        </Card>
      )
      case 'memoria': return (
        <Card icon="drive" title="Memória e processos" desc="Economize memória com muitas abas abertas.">
          <Toggle testId="lazy-start" checked={cfg.lazy_start !== false} onChange={v => set('lazy_start', v)}
            label="Iniciar o Claude só quando a aba for usada"
            desc="Ao reabrir o Órbita, as abas aparecem na hora, mas o processo do Claude Code só sobe quando você envia a primeira mensagem ou abre a aba." />
          <Row label="Suspender abas ociosas após (min)"
            desc="O processo de uma aba parada é encerrado e volta sozinho, retomando a mesma conversa. 0 = nunca. Abas trabalhando, com tarefa em segundo plano ou esperando permissão nunca são suspensas.">
            <input className="txt" data-testid="idle-suspend-minutes" type="number" min="0" max="1440"
              style={{ width: 84, padding: '6px 8px', fontSize: 14 }}
              value={cfg.idle_suspend_minutes ?? 30}
              onChange={e => set('idle_suspend_minutes', Math.max(0, Math.min(1440, Number(e.target.value) || 0)))} />
          </Row>
        </Card>
      )
      case 'telegram': return <TelegramPanel />
      case 'diagnostico': return <><ClaudeRuntimePanel /><DiagnosticsPanel /><ExecIncidentsPanel /></>
      case 'conta': return <AccountPanel />
      case 'dispositivos': return <DevicesPanel />
      case 'tailscale': return <><TailscaleHttps /><TailscaleConnect /></>
      case 'obrain': return <ObrainSettings />
      case 'admin-usuarios': return isAdmin ? <AdminUsersPanel /> : null
      case 'admin-cadastro': return isAdmin ? <AdminSignupPanel /> : null
      case 'admin-gateway': return isAdmin ? <AdminGatewayPanel /> : null
      default: return null
    }
  }

  const nav = (
    <nav className="st-nav" aria-label="Seções das Configurações" data-testid="settings-nav">
      {sections.map((x, i) => (
        <React.Fragment key={x.id}>
        {x.needsAdmin && !sections[i - 1]?.needsAdmin && (
          <div className="st-nav-group" data-testid="settings-nav-admin-group" role="separator" aria-label="Administração">Administração</div>
        )}
        <button className={'st-nav-item' + (current === x.id ? ' on' : '')} data-testid={`settings-nav-${x.id}`}
          aria-current={current === x.id ? 'page' : undefined} onClick={() => setSection(x.id)}>
          <span className="st-nav-ico">{x.icon}</span>
          <span>{x.label}</span>
          {x.id === 'atualizacoes' && novo && <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#3b82f6' }} />}
          {isMobile && <span className="st-nav-chev">›</span>}
        </button>
        </React.Fragment>
      ))}
    </nav>
  )

  return (
    <div className={'scr' + (active ? ' on' : '')} id="settings">
      <div className="top">
        <button onClick={back} data-testid="settings-back">‹ Voltar</button>
        <div className="title">{isMobile && section ? title : 'Configurações'}</div>
      </div>
      <div className={'st-wrap' + (isMobile ? ' mobile' : '')}>
        {(!isMobile || !section) && nav}
        {current && (
          <div className="st-content" data-testid="settings-content">
            {!isMobile && <div className="st-title-row"><h2>{title}</h2></div>}
            {renderSection()}
            {saveBar}
          </div>
        )}
      </div>
    </div>
  )
}
