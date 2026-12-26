// P10.1 — Configurações → "Órbita Brain": bases de conhecimento, associação de projetos, motores, backup.
import React, { useCallback, useEffect, useState } from 'react'
import { Card, Row } from '../settings/ui'
import Icon from '../Icon'
import SyncPanel from './SyncPanel'
import FolderBrowserModal from '../FolderBrowserModal'
import { oGet, oPost, fmtDate } from './obrainApi'
import ObrainInstructions from './ObrainInstructions'
import ObrainAccess from './ObrainAccess'
import { setPref } from './execStore'

const SCOPE_LABEL = { personal: 'Pessoal', corporate: 'Corporativo', project: 'Específico de projeto' }
const slug = (s) => String(s || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40)

// P10.1.12 — preferência pessoal: retorno automático de relatórios (padrão Manual; análise automática desligada).
function ReportReturnCard() {
  const [pref, setP] = useState(null)
  const [msg, setMsg] = useState('')
  useEffect(() => { oGet('report-pref').then(r => { if (r.ok) setP(r.pref) }) }, [])
  const save = async (mode, auto) => {
    const r = await oPost('report-pref', { mode, auto_analyze: auto })
    if (r.ok) { setP(r.pref); setPref(r.pref); setMsg('Preferência salva.') } else setMsg(r.error || 'Falhou.')
  }
  if (!pref) return null
  return (
    <Card icon="brain" title="Retorno automático de relatórios" desc="O que acontece quando um prompt executado no Claude Code termina. Você ainda pode escolher outro modo a cada execução.">
      <div data-testid="ob-pref-return">
        <label className="ob-radio"><input type="radio" name="pref-ret" checked={pref.mode === 'manual'} onChange={() => save('manual', false)} data-testid="ob-pref-manual" />
          <span><b>Manual</b> (padrão) — você envia o resultado ao Brain quando quiser.</span></label>
        <label className="ob-radio"><input type="radio" name="pref-ret" checked={pref.mode === 'review'} onChange={() => save('review', pref.auto_analyze)} data-testid="ob-pref-review" />
          <span><b>Automático com revisão</b> — o resultado aparece na conversa; você revisa e confirma o envio.</span></label>
        <label className="ob-radio ob-sub"><input type="checkbox" disabled={pref.mode !== 'review'} checked={pref.auto_analyze} onChange={e => save('review', e.target.checked)} data-testid="ob-pref-auto" />
          <span>Analisar automaticamente, sem esperar minha confirmação. Consome uma interação adicional do Brain por execução concluída. Desligado por padrão.</span></label>
        {msg && <div className="st-msg ok" role="status">{msg}</div>}
      </div>
    </Card>
  )
}

// P10.1.32 — preferência pessoal: sessões concluídas (padrão: sugerir fechamento; nunca fecha sozinho; o modo automático não existe nesta versão).
export function SessionWrapCard() {
  const [pref, setP] = useState(null)
  const [msg, setMsg] = useState('')
  useEffect(() => { oGet('session-wrap/pref').then(r => { if (r.ok) setP(r.pref) }) }, [])
  const save = async (mode) => {
    const r = await oPost('session-wrap/pref', { mode })
    if (r.ok) { setP(r.pref); setMsg('Preferência salva.') } else setMsg(r.error || 'Falhou.')
  }
  if (!pref) return null
  return (
    <Card icon="brain" title="Sessões concluídas" desc="O que o Órbita faz quando a sessão de um prompt já cumpriu a função (execução concluída, relatório capturado, sem pendências). O Órbita nunca fecha sozinho: você sempre clica.">
      <div data-testid="ob-pref-wrap">
        <label className="ob-radio"><input type="radio" name="pref-wrap" checked={pref.mode === 'suggest'} onChange={() => save('suggest')} data-testid="ob-pref-wrap-suggest" />
          <span><b>Sugerir fechamento</b> (padrão) — mostra «Função concluída — fechar sessão?» com Fechar e Manter aberta. A sessão continua reabrível com a conversa.</span></label>
        <label className="ob-radio"><input type="radio" name="pref-wrap" checked={pref.mode === 'manual'} onChange={() => save('manual')} data-testid="ob-pref-wrap-manual" />
          <span><b>Manual</b> — sem sugestões; você fecha as abas quando quiser.</span></label>
        {msg && <div className="st-msg ok" role="status">{msg}</div>}
      </div>
    </Card>
  )
}

function InstructionsCard({ cfg }) {
  const [target, setTarget] = useState('global')
  const proj = cfg.projects?.find(p => p.path === target)
  return (
    <Card icon="brain" title="Instruções" desc="Instruções globais e específicas por projeto (também no cabeçalho de cada Brain). As regras de segurança do Órbita são fixas e não editáveis.">
      <select className="txt" value={target} onChange={e => setTarget(e.target.value)} aria-label="Brain" data-testid="ob-instr-target">
        <option value="global">Brain global</option>
        {(cfg.projects || []).map(p => <option key={p.key} value={p.path}>{p.name}</option>)}
      </select>
      <ObrainInstructions key={target} project={target} projectName={target === 'global' ? 'Brain global' : `${proj?.name || ''} Brain`} />
    </Card>
  )
}

export default function ObrainSettings() {
  const [cfg, setCfg] = useState(null)
  const [denied, setDenied] = useState('')
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState('')
  const [form, setForm] = useState({ mode: 'existing', path: '', name: '', scope: 'personal', url: '' })
  const [needInit, setNeedInit] = useState(false)
  const [gitBase, setGitBase] = useState('')
  const [backups, setBackups] = useState([])
  const [restoreName, setRestoreName] = useState('')
  const [browsing, setBrowsing] = useState(false)
  const [insp, setInsp] = useState(null)
  const [pw, setPw] = useState('')

  const load = useCallback(async () => {
    const r = await oGet('config')
    if (r.status === 403) { setDenied(r.error || 'Apenas o administrador usa o Órbita Brain.'); return }
    setCfg(r)
    setGitBase(g => g || r.global_base_id || r.bases?.[0]?.id || '')
    const b = await oGet('backups'); setBackups(b.backups || [])
  }, [])
  useEffect(() => { load() }, [load])

  const run = async (name, fn) => {
    setBusy(name); setMsg(null)
    const r = await fn()
    setBusy('')
    if (!r.ok) { setMsg({ kind: 'err', text: r.error || 'Falhou.' }); if (r.can_init) setNeedInit(true) } else { setNeedInit(false); await load() }
    return r
  }

  if (denied) return <Card icon="brain" title="Órbita Brain"><div className="st-msg err" role="status">{denied}</div></Card>
  if (!cfg) return <Card icon="brain" title="Órbita Brain"><div className="st-row-desc">Carregando…</div></Card>

  const addBase = () => run('add', async () => {
    if (form.mode === 'clone') {
      if (!window.confirm(`Clonar ${form.url} em\n${form.path}?\n\nUsa a autenticação Git já configurada neste computador.`)) return { ok: true }
      const r = await oPost('bases/clone', { url: form.url, dest: form.path, confirm: true, name: form.name, scope: form.scope }, 600000)
      if (r.ok) setMsg({ kind: 'ok', text: 'Repositório clonado e base cadastrada.' })
      return r
    }
    const r = await oPost('bases', { path: form.path, name: form.name, scope: form.scope, init: form.mode === 'init' })
    if (r.ok) setMsg({ kind: 'ok', text: form.mode === 'init' ? `Estrutura criada (${(r.created || []).length} arquivos novos; ${(r.skipped || []).length} já existiam e foram preservados).` : 'Base cadastrada.' })
    return r
  })

  const inspect = async (path) => {
    setBusy('insp'); setMsg(null); setInsp(null)
    const r = await oPost('kb/inspect', { path: path ?? form.path })
    setBusy('')
    if (!r.ok) { setMsg({ kind: 'err', text: r.error || 'Não foi possível verificar a pasta.' }); return }
    setInsp(r)
    setForm(f => ({ ...f, mode: r.is_kb ? 'existing' : 'init' }))
  }
  const upgrade = (baseId) => run('up', async () => {
    const r = await oPost('kb/upgrade', { base: baseId, confirm: true })
    if (r.ok) setMsg({ kind: 'ok', text: `${(r.created || []).length} arquivo(s) criado(s); ${(r.skipped || []).length} já existiam e foram preservados.` })
    return r
  })
  const projects = cfg.projects || []
  return (
    <>
      <Card icon="brain" title="Órbita Brain — bases de conhecimento"
        desc="O conhecimento é seu, não do provedor de IA: fica numa pasta (idealmente um repositório Git privado), fora do código do Órbita. Conversas ficam só neste computador.">
        {cfg.bases.length === 0 && <div className="st-row-desc" data-testid="ob-no-bases">Nenhuma base cadastrada. Adicione uma pasta existente, inicialize uma nova ou clone um repositório privado.</div>}
        {cfg.bases.map(b => (
          <div key={b.id} className="ob-base" data-testid="ob-base">
            <div className="ob-line"><b>{b.name}</b> <span className="ob-badge ob-muted">{SCOPE_LABEL[b.scope] || b.scope}</span>
              {cfg.global_base_id === b.id && <span className="ob-badge ob-ok">global</span>}
              {cfg.default_base_id === b.id && <span className="ob-badge ob-ok" data-testid="ob-default-badge">padrão para novos projetos</span>}</div>
            <div className="st-row-desc"><code>{b.path}</code></div>
            <div className="ob-actions">
              <button className="confirm-btn" onClick={() => setGitBase(b.id)}><Icon name="refresh" /> Estado do Git</button>
              <button className="confirm-btn" onClick={() => { if (window.confirm('Criar os arquivos que faltam no formato atual? Nada existente é sobrescrito.')) upgrade(b.id) }} data-testid="ob-upgrade"><Icon name="plus" /> Completar estrutura</button>
              {cfg.default_base_id !== b.id && <button className="confirm-btn" onClick={() => run('d', () => oPost('bases/default', { id: b.id }))} data-testid="ob-make-default">Usar como padrão (novos projetos)</button>}
              {cfg.global_base_id !== b.id && <button className="confirm-btn" onClick={() => run('g', () => oPost('bases/global', { id: b.id }))}>Usar como base global</button>}
              <button className="confirm-btn" onClick={() => { if (window.confirm(`Remover "${b.name}" do Órbita?\nOs arquivos da pasta NÃO são apagados.`)) run('rm', () => oPost('bases/remove', { id: b.id })) }}><Icon name="trash" /> Remover cadastro</button>
            </div>
          </div>
        ))}
        {gitBase && cfg.bases.some(b => b.id === gitBase) && <SyncPanel baseId={gitBase} baseName={cfg.bases.find(b => b.id === gitBase)?.name} />}
      </Card>

      <Card icon="plus" title="Adicionar base">
        <Row label="Como" stack>
          <select className="txt" value={form.mode} onChange={e => { setForm(f => ({ ...f, mode: e.target.value })); setNeedInit(false) }} data-testid="ob-mode">
            <option value="existing">Usar pasta existente</option>
            <option value="init">Inicializar nova base (não sobrescreve arquivos)</option>
            <option value="clone">Clonar repositório privado</option>
          </select>
        </Row>
        {form.mode === 'clone' && <Row label="URL do repositório" desc="https://github.com/dono/repo.git ou git@github.com:dono/repo.git (sem token na URL)" stack>
          <input className="txt" value={form.url} onChange={e => setForm(f => ({ ...f, url: e.target.value }))} data-testid="ob-url" /></Row>}
        <Row label={form.mode === 'clone' ? 'Pasta de destino (absoluta)' : 'Qual é a pasta da sua base de conhecimento?'} desc="Ex.: C:\Projetos\adapt-brain — pode ser qualquer pasta autorizada, inclusive um repositório Git ou um cofre do Obsidian." stack>
          <div className="ob-pick">
            <input className="txt ob-grow" placeholder="C:\Projetos\adapt-brain" value={form.path} onChange={e => { setForm(f => ({ ...f, path: e.target.value })); setInsp(null) }} data-testid="ob-path" />
            <button className="confirm-btn" onClick={() => setBrowsing(true)} data-testid="ob-pick"><Icon name="folder-open" /> Escolher pasta…</button>
            {form.mode !== 'clone' && <button className="confirm-btn" disabled={!form.path.trim() || !!busy} onClick={() => inspect()} data-testid="ob-inspect"><Icon name="search" /> Verificar</button>}
          </div></Row>
        {insp && <div className="ob-inspect" data-testid="ob-inspect-result">
          <div><b>{insp.is_kb ? 'Base encontrada' : insp.exists ? (insp.empty ? 'Pasta vazia' : 'Pasta sem estrutura de base') : 'Pasta ainda não existe'}</b>
            {insp.is_kb && <> — {insp.registry?.name} ({insp.registry?.scope}, esquema v{insp.registry?.schema_version})</>}</div>
          {insp.git?.is_repo ? <div>Git: ramo <code>{insp.git.branch || '(destacado)'}</code>{Object.keys(insp.git.remotes || {}).length ? <> · remoto <code>{Object.values(insp.git.remotes)[0]}</code></> : ' · sem remoto'} · {insp.git.dirty ? `${insp.git.changes.length} alteração(ões) pendente(s)` : 'sem alterações pendentes'}</div>
            : <div>Não é um repositório Git{insp.git?.inside_other_repo ? ' (está dentro de outro repositório)' : ''}. O histórico e o compartilhamento por Git ficam desativados até você versionar a pasta.</div>}
          {insp.obsidian && <div>Cofre do Obsidian detectado: a configuração <code>.obsidian/</code> não será tocada.</div>}
          {insp.is_kb && insp.plan?.missing?.length > 0 && <div>Faltam {insp.plan.missing.length} arquivo(s) do formato atual (nada existente será sobrescrito): <code>{insp.plan.missing.slice(0, 4).join(', ')}{insp.plan.missing.length > 4 ? '…' : ''}</code></div>}
          {!insp.is_kb && <div>Para usar esta pasta, o Órbita criará a estrutura (README, BRAIN, registry, global/, projects/, playbooks/). Arquivos existentes são preservados. Escolha &ldquo;Inicializar&rdquo; e confirme.</div>}
          {insp.already_added && <div>Esta pasta já está cadastrada.</div>}
        </div>}
        <Row label="Nome" stack><input className="txt" value={form.name} maxLength={60} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} data-testid="ob-name" /></Row>
        <Row label="Escopo" stack>
          <select className="txt" value={form.scope} onChange={e => setForm(f => ({ ...f, scope: e.target.value }))}>
            {Object.entries(SCOPE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select></Row>
        <div className="st-row-desc">Leitura no GitHub vale para o repositório inteiro: para isolar clientes, use repositórios diferentes por escopo.</div>
        <div className="ob-actions">
          <button className="confirm-btn" disabled={!!busy || !form.path.trim() || (form.mode === 'clone' && !form.url.trim())} onClick={addBase} data-testid="ob-add">
            <Icon name="plus" /> {busy === 'add' ? 'Trabalhando…' : form.mode === 'clone' ? 'Clonar e cadastrar' : form.mode === 'init' ? 'Inicializar e cadastrar' : 'Cadastrar'}
          </button>
          {needInit && <button className="confirm-btn" onClick={() => { setForm(f => ({ ...f, mode: 'init' })); setNeedInit(false) }}>Inicializar esta pasta como base</button>}
        </div>
        {msg && <div className={'st-msg ' + msg.kind} role="status" data-testid="ob-msg">{msg.text}</div>}
        {browsing && <FolderBrowserModal mode="root" title="Pasta da base de conhecimento" onClose={() => setBrowsing(false)}
          onAddRoot={(p) => { setForm(f => ({ ...f, path: p })); setBrowsing(false); inspect(p) }} />}
      </Card>

      <InstructionsCard cfg={cfg} />
      <ReportReturnCard />
      <SessionWrapCard />

      <ObrainAccess projects={cfg.projects || []} />

      <Card icon="folder" title="Projetos do Órbita ↔ bases" desc="Cada projeto tem um identificador estável na base. O Brain do projeto só enxerga a pasta do próprio projeto e, se autorizado, o conhecimento global.">
        {projects.length === 0 && <div className="st-row-desc">Abra um projeto no Órbita para associá-lo.</div>}
        {projects.map(p => <AssocRow key={p.key} p={p} bases={cfg.bases} onSave={(body) => run('assoc', () => oPost('associate', body))} />)}
      </Card>

      <Card icon="brain" title="Motores de IA" desc="O Brain usa só motores que você autoriza aqui. Nada de API paga ou troca automática: se o motor atingir o limite, a conversa é preservada e você decide.">
        {cfg.engines.map(e => (
          <Row key={e.id} label={e.label} desc={e.available ? 'disponível' : (e.reason || 'indisponível')}>
            <input type="checkbox" role="switch" className="st-switch" checked={e.allowed}
              onChange={ev => { const allowed = cfg.engines.filter(x => (x.id === e.id ? ev.target.checked : x.allowed)).map(x => x.id)
                run('eng', () => oPost('engines', { allowed, default: allowed.includes(cfg.default_engine) ? cfg.default_engine : allowed[0] })) }} />
          </Row>))}
      </Card>

      <Card icon="download" title="Conversas locais: exportar, backup e restauração" desc={`As conversas ficam em ${cfg.data_dir} (SQLite) e nunca vão para o Git. O conhecimento sincronizado é a base acima.`}>
        <div className="ob-actions">
          <a className="confirm-btn" href="/api/obrain/export?format=md" download data-testid="ob-export-md"><Icon name="download" /> Exportar Markdown</a>
          <a className="confirm-btn" href="/api/obrain/export" download><Icon name="download" /> Exportar JSON</a>
          <button className="confirm-btn" disabled={!!busy} onClick={() => run('bk', () => oPost('backups/make'))} data-testid="ob-backup"><Icon name="upload" /> Fazer backup agora</button>
        </div>
        <Row label="Backup criptografado (para levar o histórico a outro computador)" desc="Senha de 8+ caracteres. Ela NÃO é guardada: sem ela o arquivo não abre." stack>
          <div className="ob-pick"><input className="txt ob-grow" type="password" autoComplete="new-password" value={pw} onChange={e => setPw(e.target.value)} placeholder="senha do backup" data-testid="ob-bk-pw" />
            <button className="confirm-btn" disabled={!!busy || pw.length < 8} onClick={async () => { const r = await run('bke', () => oPost('backups/encrypted', { password: pw }, 120000)); if (r?.ok) { setPw(''); setMsg({ kind: 'ok', text: `Backup criptografado criado: ${r.name}` }) } }} data-testid="ob-bk-enc"><Icon name="lock" /> Criar backup criptografado</button></div></Row>
        {backups.length > 0 && <>
          <Row label="Restaurar backup" stack desc="Cria antes uma cópia de segurança do banco atual.">
            <select className="txt" value={restoreName} onChange={e => setRestoreName(e.target.value)}>
              <option value="">Escolha…</option>{backups.map(b => <option key={b.name} value={b.name}>{b.encrypted ? '🔒 ' : ''}{b.name} · {fmtDate(b.mtime)}</option>)}
            </select></Row>
          <button className="confirm-btn" disabled={!restoreName || !!busy} data-testid="ob-restore"
            onClick={() => {
              if (!window.confirm(`Restaurar ${restoreName}? As conversas atuais serão substituídas (cópia de segurança automática).`)) return
              const enc = restoreName.endsWith('.enc')
              run('rs', () => oPost(enc ? 'backups/restore-encrypted' : 'backups/restore', enc ? { name: restoreName, password: pw, confirm: true } : { name: restoreName, confirm: true }))
            }}>
            Restaurar</button></>}
      </Card>
    </>
  )
}

function AssocRow({ p, bases, onSave }) {
  const a = p.association
  const [baseId, setBaseId] = useState(a?.base_id || '')
  const [pid, setPid] = useState(a?.project_id || slug(p.name))
  const [useGlobal, setUseGlobal] = useState(a ? a.use_global !== false : true)
  return (
    <div className="ob-assoc" data-testid="ob-assoc">
      <div className="ob-line"><b>{p.name}</b>{a ? <span className="ob-badge ob-ok">associado</span> : <span className="ob-badge ob-muted">sem base</span>}</div>
      <div className="ob-actions">
        <select className="txt" value={baseId} onChange={e => setBaseId(e.target.value)} aria-label="Base" data-testid="ob-assoc-base">
          <option value="">— nenhuma —</option>{bases.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}
        </select>
        <input className="txt" value={pid} onChange={e => setPid(slug(e.target.value))} aria-label="Identificador do projeto" data-testid="ob-assoc-id" />
        <label className="ob-check"><input type="checkbox" checked={useGlobal} onChange={e => setUseGlobal(e.target.checked)} /> usa conhecimento global</label>
        <button className="confirm-btn" disabled={!!baseId && !pid} onClick={() => onSave({ project_path: p.path, base_id: baseId, project_id: pid, use_global: useGlobal, title: p.name })} data-testid="ob-assoc-save">Salvar</button>
      </div>
    </div>
  )
}
