// P10.1.4 — Assistente de primeiro uso do Brain: explica em linguagem simples, escolhe/cria a base, associa o projeto e abre a conversa.
// Usa as rotas setup/defaults e setup/apply (uma chamada cria/clona/escolhe a base, completa só o que falta, define a base padrão e associa).
import React, { useEffect, useState } from 'react'
import Icon from '../Icon'
import FolderBrowserModal from '../FolderBrowserModal'
import { oGet, oPost } from './obrainApi'

const slug = (s) => String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40)

const OPTIONS = [
  ['registered', 'Usar uma base já cadastrada', 'Você já configurou uma base antes: basta ligar este projeto a ela.'],
  ['new', 'Criar uma base local nova', 'O Órbita cria uma pasta de documentos sua. Você pode ligar ao GitHub depois.'],
  ['folder', 'Usar uma pasta que já existe', 'Pode ser um repositório Git ou um cofre do Obsidian: seus arquivos são preservados.'],
  ['clone', 'Conectar um repositório Git existente', 'Baixa o repositório (GitHub etc.) usando o login do Git deste computador.'],
]

export default function ObrainSetup({ project, projectName, suggestion, onDone, onLater }) {
  const [d, setD] = useState(null)
  const [step, setStep] = useState(suggestion ? 'suggest' : 'intro')
  const [mode, setMode] = useState('new')
  const [path, setPath] = useState('')
  const [name, setName] = useState('')
  const [scope, setScope] = useState('personal')
  const [url, setUrl] = useState('')
  const [baseId, setBaseId] = useState(suggestion?.base?.id || '')
  const [pid, setPid] = useState(suggestion?.project_id || '')
  const [makeDefault, setMakeDefault] = useState(true)
  const [useGlobal, setUseGlobal] = useState(true)
  const [insp, setInsp] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [browsing, setBrowsing] = useState(false)

  useEffect(() => {
    let off = false
    oGet('setup/defaults', { project }).then(r => {
      if (off || !r.ok) return
      setD(r)
      setPath(p => p || r.default_path)
      setPid(p => p || r.suggested_project_id || slug(projectName))
      setBaseId(b => b || r.default_base_id || r.bases?.[0]?.id || '')
      if (r.bases?.length) setMode('registered')
    })
    return () => { off = true }
  }, [project, projectName])

  const inspect = async (p) => {
    setInsp(null)
    if (!p) return
    const r = await oPost('kb/inspect', { path: p })
    if (r.ok) setInsp(r)
  }
  useEffect(() => { if (step === 'where' && (mode === 'new' || mode === 'folder')) inspect(path) }, [step, mode]) // eslint-disable-line

  const apply = async (body, createConfirmed) => {
    setBusy(true); setErr('')
    const r = await oPost('setup/apply', { project_path: project === 'global' ? '' : project, title: projectName, ...body, create: createConfirmed === true }, 600000)
    setBusy(false)
    if (!r.ok) { setErr(r.error || 'Não foi possível concluir.'); return }
    onDone?.(r)
  }
  const finish = () => {
    if (mode === 'registered') return apply({ mode, base_id: baseId, project_id: pid, use_global: useGlobal })
    return apply({ mode, path, name: name || (mode === 'clone' ? '' : 'Meu Brain'), scope, project_id: pid, clone_url: url, make_default: makeDefault, use_global: useGlobal }, true)
  }
  const isGlobal = project === 'global'
  const hasBases = (d?.bases || []).length > 0

  if (step === 'suggest' && suggestion) {
    return (
      <div className="ob-setup" data-testid="ob-setup" role="region" aria-label="Associar base">
        <h3>Usar a base “{suggestion.base.name}” neste projeto?</h3>
        <p className="st-row-desc">Você já tem uma base padrão. Este projeto ({projectName}) ficaria com o identificador <code>{pid}</code> nela.
          {suggestion.needs_scope_confirmation && <b> Esta é uma base corporativa: confirme apenas se este projeto pertence a ela.</b>}</p>
        <div className="ob-actions">
          <button className="confirm-btn ob-primary" disabled={busy} data-testid="ob-suggest-accept"
            onClick={() => apply({ mode: 'registered', base_id: suggestion.base.id, project_id: pid, use_global: useGlobal })}><Icon name="check" /> Sim, associar</button>
          <button className="confirm-btn" onClick={() => setStep('intro')} data-testid="ob-suggest-other">Escolher outra base…</button>
          <button className="confirm-btn" onClick={onLater}>Agora não</button>
        </div>
        {err && <div className="st-msg err" role="alert">{err}</div>}
      </div>
    )
  }

  if (step === 'intro') {
    return (
      <div className="ob-setup" data-testid="ob-setup" role="region" aria-label="Configurar o Brain">
        <h3>Vamos preparar o seu Brain</h3>
        <p><b>O que é:</b> o Órbita Brain é um assistente de planejamento permanente deste projeto. Ele lembra das conversas e sugere próximos passos — não executa comandos nem altera código.</p>
        <p><b>Base de conhecimento:</b> uma pasta com documentos <b>Markdown</b> (contexto, decisões, prompts). É dela que o Brain lê o que sabe sobre o projeto.</p>
        <p><b>Onde ficam as coisas:</b> as <b>conversas</b> ficam só neste computador; os <b>documentos</b> ficam na pasta da base, que é sua. Você pode sincronizar a pasta com o <b>GitHub</b> para guardar histórico e compartilhar com colaboradores autorizados. O <b>Obsidian</b> é opcional: se quiser, abra a mesma pasta nele para editar os documentos.</p>
        <div className="ob-actions">
          <button className="confirm-btn ob-primary" onClick={() => setStep('choose')} data-testid="ob-setup-start"><Icon name="play" /> Configurar agora</button>
          <button className="confirm-btn" onClick={onLater} data-testid="ob-setup-later">Configurar mais tarde</button>
        </div>
      </div>
    )
  }

  if (step === 'choose') {
    const opts = OPTIONS.filter(([k]) => k !== 'registered' || hasBases)
    return (
      <div className="ob-setup" data-testid="ob-setup" role="region" aria-label="Escolher a base">
        <div className="ob-steps">Passo 1 de 3 · Escolher a base</div>
        <div className="ob-opts" role="radiogroup">
          {opts.map(([k, t, desc]) => (
            <button key={k} type="button" role="radio" aria-checked={mode === k} className={'ob-opt' + (mode === k ? ' on' : '')} onClick={() => setMode(k)} data-testid={`ob-opt-${k}`}>
              <span><b>{t}</b><br /><span className="st-row-desc">{desc}</span></span>
            </button>))}
        </div>
        <div className="ob-actions">
          <button className="confirm-btn ob-primary" onClick={() => setStep(mode === 'registered' ? 'assoc' : 'where')} data-testid="ob-next-1">Continuar</button>
          <button className="confirm-btn" onClick={onLater}>Configurar mais tarde</button>
        </div>
      </div>
    )
  }

  if (step === 'where') {
    const t = d?.target
    return (
      <div className="ob-setup" data-testid="ob-setup" role="region" aria-label="Local da base">
        <div className="ob-steps">Passo 2 de 3 · Onde fica</div>
        {mode === 'clone' && <label className="st-row-label">Endereço do repositório
          <input className="txt" value={url} placeholder="https://github.com/empresa/brain.git" onChange={e => setUrl(e.target.value)} data-testid="ob-setup-url" /></label>}
        <label className="st-row-label">{mode === 'clone' ? 'Pasta de destino' : mode === 'folder' ? 'Pasta existente' : 'Pasta da nova base'}
          <div className="ob-pick">
            <input className="txt ob-grow" value={path} onChange={e => { setPath(e.target.value); setInsp(null) }} onBlur={() => mode !== 'clone' && inspect(path)} data-testid="ob-setup-path" />
            <button className="confirm-btn" onClick={() => setBrowsing(true)} data-testid="ob-setup-pick"><Icon name="folder-open" /> Escolher pasta…</button>
          </div>
        </label>
        {mode === 'new' && path === d?.default_path && <div className="st-row-desc">Sugestão: sua pasta de Documentos ({d?.documents_dir}). Você pode editar o caminho.</div>}
        {d?.target?.synced_folder && path === d?.default_path && <div className="st-msg" data-testid="ob-setup-synced" role="note">Esta pasta fica dentro de um serviço de sincronização (OneDrive, Dropbox, iCloud…). Funciona, mas evite abrir a mesma base em dois computadores ao mesmo tempo e não use também o Git da mesma pasta em outro lugar: dois sincronizadores podem criar cópias conflitantes. Se preferir, escolha uma pasta fora dele.</div>}
        {insp && <div className="ob-inspect" data-testid="ob-setup-insp">
          {insp.exists ? (insp.is_kb ? <div><b>Base do Órbita encontrada</b> — só será completado o que faltar.</div> : insp.empty ? <div>Pasta vazia: será usada como base.</div>
            : <div><b>Pasta com arquivos</b> — eles serão preservados; o Órbita só adiciona a estrutura que faltar.</div>) : <div>A pasta ainda não existe e será criada (você confirma abaixo).</div>}
          {insp.git?.is_repo && <div>Repositório Git detectado (ramo <code>{insp.git.branch || '?'}</code>{Object.keys(insp.git.remotes || {}).length ? <>, remoto <code>{Object.values(insp.git.remotes)[0]}</code></> : ', sem remoto ainda'}).</div>}
          {insp.obsidian && <div>Cofre do Obsidian detectado: a configuração dele não será tocada.</div>}
        </div>}
        {insp === null && t && !t.exists && <div className="st-row-desc">Será criada ao confirmar.</div>}
        <label className="st-row-label">Nome da base<input className="txt" value={name} maxLength={60} placeholder="Meu Brain" onChange={e => setName(e.target.value)} data-testid="ob-setup-name" /></label>
        <label className="st-row-label">Escopo
          <select className="txt" value={scope} onChange={e => setScope(e.target.value)}>
            <option value="personal">Pessoal</option><option value="corporate">Corporativo</option><option value="project">Específico de projeto</option></select></label>
        {err && <div className="st-msg err" role="alert" data-testid="ob-setup-err">{err}</div>}
        <div className="ob-actions">
          <button className="confirm-btn ob-primary" disabled={!path.trim() || (mode === 'clone' && !url.trim())} onClick={() => setStep(isGlobal ? 'confirm' : 'assoc')} data-testid="ob-next-2">Continuar</button>
          <button className="confirm-btn" onClick={() => setStep('choose')}>Voltar</button>
        </div>
        {browsing && <FolderBrowserModal mode="root" title="Pasta da base de conhecimento" onClose={() => setBrowsing(false)}
          onAddRoot={(p) => { setPath(p); setBrowsing(false); if (mode !== 'clone') inspect(p) }} />}
      </div>
    )
  }

  if (step === 'assoc' || step === 'confirm') {
    return (
      <div className="ob-setup" data-testid="ob-setup" role="region" aria-label="Associar projeto">
        <div className="ob-steps">Passo 3 de 3 · {isGlobal ? 'Confirmar' : 'Associar este projeto'}</div>
        {mode === 'registered' && <label className="st-row-label">Base
          <select className="txt" value={baseId} onChange={e => { setBaseId(e.target.value) }} data-testid="ob-setup-base">
            {(d?.bases || []).map(b => <option key={b.id} value={b.id}>{b.name}{b.scope === 'corporate' ? ' (corporativa)' : ''}</option>)}</select></label>}
        {!isGlobal && <label className="st-row-label">Identificador do projeto na base
          <input className="txt" value={pid} onChange={e => setPid(slug(e.target.value))} data-testid="ob-setup-pid" />
          <span className="st-row-desc">Fica gravado na base e não muda se você mover a pasta do projeto.</span></label>}
        <label className="ob-check"><input type="checkbox" checked={useGlobal} onChange={e => setUseGlobal(e.target.checked)} /> também usar o conhecimento global da base</label>
        {mode !== 'registered' && <label className="ob-check"><input type="checkbox" checked={makeDefault} onChange={e => setMakeDefault(e.target.checked)} /> usar esta base como padrão para novos projetos (apenas sugere; nada é associado sozinho)</label>}
        {mode !== 'registered' && <div className="st-row-desc">Ao confirmar, o Órbita {insp && !insp.exists ? <>criará a pasta <code>{path}</code> e </> : null}completará só os arquivos que faltam, sem sobrescrever nada.</div>}
        {err && <div className="st-msg err" role="alert" data-testid="ob-setup-err">{err}</div>}
        <div className="ob-actions">
          <button className="confirm-btn ob-primary" disabled={busy || (!isGlobal && !pid) || (mode === 'registered' && !baseId)} onClick={finish} data-testid="ob-setup-finish">
            <Icon name="check" /> {busy ? 'Configurando…' : 'Concluir e abrir o Brain'}</button>
          <button className="confirm-btn" onClick={() => setStep(mode === 'registered' ? 'choose' : 'where')}>Voltar</button>
        </div>
      </div>
    )
  }
  return null
}
