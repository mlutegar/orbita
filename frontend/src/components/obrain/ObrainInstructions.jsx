// P10.1.10 — Instruções do Brain em QUATRO níveis: 1) Sistema Órbita (obrigatório, só descrito), 2) Corporativo (BRAIN.md da base), 3) Pessoal (só do usuário), 4) Projeto (INSTRUCOES.md).
// Editor com Markdown renderizado, importar/copiar/salvar/cancelar, origem e data, detecção de edição externa e "instruções efetivas".
import React, { useCallback, useEffect, useRef, useState } from 'react'
import BrainMarkdown from './BrainMarkdown'
import { oGet, oPost, copyText, fmtDate, GLOBAL } from './obrainApi'

const MAX_IMPORT = 200_000   // o servidor limita o texto final (60.000 caracteres por nível)

function Effective({ project }) {
  const [e, setE] = useState(null)
  useEffect(() => { oGet('instr/effective', { project }).then(r => r.ok && setE(r)) }, [project])
  if (!e) return <div className="st-row-desc">Carregando…</div>
  const copyAll = () => copyText(e.layers.filter(l => l.text).map(l => `# ${l.title}\n\n${l.text}`).join('\n\n---\n\n'))
  return (
    <div className="ob-effective" data-testid="ob-effective">
      <ul className="ob-rules">{(e.explain || []).map(x => <li key={x}>{x}</li>)}</ul>
      {e.layers.map((l, i) => (
        <div key={i} className="ob-layer" data-testid="ob-layer">
          <div className="ob-line"><b className="ob-grow">{l.title}</b><span className="st-row-desc">{l.origin}{l.rel ? ` · ${l.rel}` : ''}{l.modified ? ` · ${fmtDate(l.modified)}` : ''}</span></div>
          <div className="ob-lvl-affects">Quem é afetado: {l.affects}</div>
          {l.rules ? <ul className="ob-rules">{l.rules.map(r => <li key={r}>{r}</li>)}</ul>
            : l.empty ? <div className="st-row-desc">Nenhuma instrução neste nível.</div>
              : <><BrainMarkdown text={l.text} />{l.truncated && <div className="st-msg err">Acima do limite: o excedente não é enviado ao Brain.</div>}</>}
          {(l.warnings || []).length > 0 && <div className="ob-warn-box" data-testid="ob-layer-warn">Trechos que tentam sobrepor o nível 1 serão ignorados: {l.warnings.map((w, k) => <code key={k}> “{w}” </code>)}</div>}
        </div>))}
      <div className="ob-actions"><button className="confirm-btn" onClick={copyAll}>Copiar instruções efetivas</button></div>
    </div>
  )
}

function Editor({ project, scope, title, hint }) {
  const [confirm, setConfirm] = useState(false)
  const [d, setD] = useState(null)
  const [text, setText] = useState('')
  const [preview, setPreview] = useState(false)
  const [msg, setMsg] = useState({ k: '', t: '' })
  const [stale, setStale] = useState(null)
  const file = useRef(null)
  const load = useCallback(async () => {
    const r = await oGet('instr', { project, scope })
    if (r.ok) { setD(r); setText(r.text || ''); setStale(null) } else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }, [project, scope])
  useEffect(() => { setMsg({ k: '', t: '' }); load() }, [load])
  // edição externa (Obsidian/Git/outra janela) enquanto o editor está aberto: avisa sem sobrescrever o que você digitou
  useEffect(() => {
    const f = async () => {
      if (document.visibilityState !== 'visible' || !d) return
      const r = await oGet('instr', { project, scope })
      if (r.ok && r.sha !== d.sha) setStale(r)
    }
    document.addEventListener('visibilitychange', f)
    window.addEventListener('focus', f)
    return () => { document.removeEventListener('visibilitychange', f); window.removeEventListener('focus', f) }
  }, [d, project, scope])
  if (!d) return <div className="st-row-desc">Carregando…</div>
  const dirty = text !== (d.text || '')
  const save = async (confirmed = false) => {
    const r = await oPost('instr', { project, scope, text, sha: d.sha, confirm: confirmed })
    if (r.code === 'needs_confirmation') { setConfirm(true); return }
    setConfirm(false)
    if (r.ok) { setD(r); setText(r.text || ''); setStale(null); setMsg({ k: 'ok', t: 'Salvo. Vale a partir da próxima mensagem (sem criar conversa nova).' }) }
    else if (r.code === 'conflict') { setStale({ text: r.current, sha: r.sha }); setMsg({ k: 'err', t: r.error }) }
    else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }
  const importMd = (f) => {
    if (!f) return
    if (f.size > MAX_IMPORT) { setMsg({ k: 'err', t: 'Arquivo grande demais para instruções.' }); return }
    const rd = new FileReader()
    rd.onload = () => { setText(String(rd.result || '')); setMsg({ k: 'ok', t: `Importado "${f.name}". Revise e salve.` }) }
    rd.readAsText(f)
  }
  const migrate = async () => {
    const r = await oPost('instr/migrate', { project, scope })
    if (r.ok) { setD(r); setText(r.text || ''); setMsg({ k: 'ok', t: 'Instruções locais copiadas para a base.' }) } else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }
  const origin = d.source === 'base' ? `Base ${d.base_name || d.base_id} · ${d.rel}` : scope === 'personal' ? 'Pessoal (neste Órbita)' : scope === 'corporate' ? 'Sem base associada' : 'Local (neste Órbita)'
  return (
    <section className="ob-instr-ed" data-testid={`ob-instr-${scope}`}>
      <div className="ob-line"><h4 className="ob-h ob-grow">{title}</h4>
        <span className="st-row-desc" data-testid={`ob-instr-origin-${scope}`}>{origin}{d.modified ? ` · modificado em ${fmtDate(d.modified)}` : (d.exists ? '' : ' · ainda não criado')}</span></div>
      <p className="st-row-desc">{hint}</p>
      <div className="ob-lvl-affects" data-testid={`ob-instr-affects-${scope}`}><b>Quem é afetado:</b> {d.affects}. <b>Onde fica:</b> {d.storage}</div>
      {(d.warnings || []).length > 0 && <div className="ob-warn-box" role="note" data-testid="ob-instr-warn">Atenção: há trechos que tentam enfraquecer regras obrigatórias do nível 1 (ex.: “{d.warnings[0]}”). Eles serão ignorados.</div>}
      {scope === 'corporate' && !d.has_base && <div className="st-row-desc">Associe uma base de conhecimento para definir instruções corporativas compartilhadas.</div>}
      {confirm && <div className="st-msg err" role="alertdialog" data-testid="ob-instr-confirm">Este arquivo é compartilhado por quem usa a base. Salvar altera o arquivo local; os outros só recebem quando você sincronizar/publicar (nada é publicado automaticamente). Confirmar?
        <div className="ob-actions"><button className="confirm-btn ob-primary" onClick={() => save(true)} data-testid="ob-instr-confirm-yes">Confirmar e salvar</button><button className="confirm-btn" onClick={() => setConfirm(false)}>Cancelar</button></div></div>}
      {stale && <div className="st-msg err" role="alert" data-testid="ob-instr-stale">O arquivo mudou fora desta tela.
        <button className="ob-link" onClick={() => { setD({ ...d, sha: stale.sha, text: stale.text }); setText(stale.text || ''); setStale(null) }}>Recarregar a versão nova (descarta o que você digitou)</button></div>}
      {preview ? <div className="ob-instr-prev" data-testid="ob-instr-prev"><BrainMarkdown text={text} /></div>
        : <textarea className="txt ob-instr-ta" rows={14} value={text} maxLength={d.limit} readOnly={d.editable === false} onChange={e => setText(e.target.value)} spellCheck={false}
          placeholder="Markdown. Vale para todas as próximas mensagens deste Brain." data-testid={`ob-instr-text-${scope}`} />}
      <div className="st-row-desc">{text.length}/{d.limit} caracteres{dirty ? ' · alterações não salvas' : ''}</div>
      {msg.t && <div className={'st-msg ' + msg.k} role={msg.k === 'err' ? 'alert' : 'status'}>{msg.t}</div>}
      <div className="ob-actions">
        <button className="confirm-btn ob-primary" disabled={!dirty || d.editable === false} onClick={() => (d.needs_confirm ? setConfirm(true) : save(false))} data-testid={`ob-instr-save-${scope}`}>Salvar</button>
        <button className="confirm-btn" disabled={!dirty} onClick={() => { setText(d.text || ''); setMsg({ k: '', t: '' }) }}>Cancelar alterações</button>
        <button className="confirm-btn" onClick={() => setPreview(p => !p)} data-testid="ob-instr-toggle-prev">{preview ? 'Editar' : 'Visualizar Markdown'}</button>
        <button className="confirm-btn" onClick={() => file.current?.click()}>Importar Markdown</button>
        <input ref={file} type="file" accept=".md,.markdown,.txt,text/markdown,text/plain" hidden onChange={e => { importMd(e.target.files?.[0]); e.target.value = '' }} />
        <button className="confirm-btn" onClick={async () => setMsg(await copyText(text) ? { k: 'ok', t: 'Copiado.' } : { k: 'err', t: 'Não foi possível copiar.' })}>Copiar</button>
        <a className="confirm-btn" href={`/api/obrain/instr/export?scope=${scope}&project=${encodeURIComponent(project)}`} download data-testid={`ob-instr-export-${scope}`}>Exportar .md</a>
        {scope === 'personal' && !text.trim() && <button className="confirm-btn" onClick={async () => { const r = await oGet('instr/template'); if (r.ok) setText(r.text) }} data-testid="ob-instr-template">Usar modelo de gestão de projetos</button>}
        {d.source === 'base' && d.local?.trim() && !(d.text || '').trim() && <button className="confirm-btn" onClick={migrate} data-testid="ob-instr-migrate">Migrar texto local para a base</button>}
      </div>
      {d.source === 'local' && !d.has_base && <div className="st-row-desc">Sem base associada: o texto fica salvo localmente. Ao associar uma base, você pode migrá-lo explicitamente.</div>}
    </section>
  )
}

export default function ObrainInstructions({ project, projectName }) {
  const [eff, setEff] = useState(false)
  const isGlobal = project === GLOBAL
  return (
    <div className="ob-pane ob-instr" data-testid="ob-instr">
      <div className="ob-line"><h3 className="ob-h ob-grow">Instruções — {projectName || 'Brain'}</h3>
        <button className="confirm-btn" onClick={() => setEff(v => !v)} data-testid="ob-instr-eff-btn">{eff ? 'Voltar ao editor' : 'Ver instruções efetivas e precedência'}</button></div>
      <p className="st-row-desc">Quatro níveis, do mais geral ao mais específico. O <b>Nível 1 (Sistema Órbita)</b> é obrigatório e não pode ser desativado. As alterações valem já na próxima mensagem, inclusive em conversas existentes.</p>
      {eff ? <Effective project={project} /> : <>
        <SystemLevel />
        <Editor project={project} scope="corporate" title="Nível 2 — Corporativo" hint="Política compartilhada pelos colaboradores autorizados da base (arquivo BRAIN.md). Use o título “Políticas obrigatórias” para o que não pode ser sobrescrito por instruções pessoais ou de projeto." />
        <Editor project={project} scope="personal" title="Nível 3 — Pessoal" hint="Sua metodologia e seu estilo (ex.: numeração de prompts, Git, testes, comunicação). Vale em todos os seus Brains e não afeta outros colaboradores. Você pode importar aqui, por inteiro, as instruções que usa em outro assistente." />
        {!isGlobal && <Editor project={project} scope="project" title="Nível 4 — Projeto" hint="Regras particulares: arquitetura, tecnologias, convenções, ambientes, critérios de aceitação (arquivo INSTRUCOES.md do projeto). Complementa os níveis 2 e 3." />}
      </>}
    </div>
  )
}

function SystemLevel() {
  const [e, setE] = useState(null)
  const [open, setOpen] = useState(false)
  useEffect(() => { if (open && !e) oGet('instr/effective', { project: GLOBAL }).then(r => r.ok && setE(r.layers.find(l => l.key === 'system'))) }, [open, e])
  return (
    <section className="ob-lvl ob-lvl-lock" data-testid="ob-instr-system">
      <div className="ob-lvl-head"><b className="ob-grow">Nível 1 — Sistema Órbita</b><span className="ob-badge ob-muted">obrigatório · somente leitura</span>
        <button className="ob-link" onClick={() => setOpen(o => !o)} aria-expanded={open}>{open ? 'ocultar diretrizes' : 'ver diretrizes públicas'}</button></div>
      <div className="ob-lvl-affects">Quem é afetado: todos os usuários e Brains. Segurança e comportamento técnico: nenhuma instrução dos outros níveis sobrepõe estas regras.</div>
      {open && e && <ul className="ob-rules">{e.rules.map(r => <li key={r}>{r}</li>)}</ul>}
    </section>
  )
}
