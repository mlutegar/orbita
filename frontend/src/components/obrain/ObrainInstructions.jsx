// P10.1.7 — Instruções do Brain em três níveis: 1) sistema (fixas, só descritas), 2) globais do usuário, 3) específicas do projeto.
// Editor com Markdown renderizado, importar/copiar/salvar/cancelar, origem e data, detecção de edição externa e "instruções efetivas".
import React, { useCallback, useEffect, useRef, useState } from 'react'
import BrainMarkdown from './BrainMarkdown'
import { oGet, oPost, copyText, fmtDate, GLOBAL } from './obrainApi'

const MAX_IMPORT = 200_000

function Effective({ project }) {
  const [e, setE] = useState(null)
  useEffect(() => { oGet('instr/effective', { project }).then(r => r.ok && setE(r)) }, [project])
  if (!e) return <div className="st-row-desc">Carregando…</div>
  return (
    <div className="ob-effective" data-testid="ob-effective">
      <p className="st-row-desc">{e.precedence}</p>
      {e.layers.map((l, i) => (
        <div key={i} className="ob-layer" data-testid="ob-layer">
          <div className="ob-line"><b className="ob-grow">Nível {l.level} — {l.title}</b>
            <span className="st-row-desc">{l.origin}{l.rel ? ` · ${l.rel}` : ''}{l.modified ? ` · ${fmtDate(l.modified)}` : ''}</span></div>
          {l.rules ? <ul className="ob-rules">{l.rules.map(r => <li key={r}>{r}</li>)}</ul>
            : <><BrainMarkdown text={l.text} />{l.truncated && <div className="st-msg err">Acima do limite: o excedente não é enviado ao Brain.</div>}</>}
        </div>))}
      {e.layers.length === 1 && <div className="st-row-desc">Nenhuma instrução editável definida: vale só o nível 1.</div>}
    </div>
  )
}

function Editor({ project, scope, title, hint }) {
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
  const save = async () => {
    const r = await oPost('instr', { project, scope, text, sha: d.sha })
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
  const origin = d.source === 'base' ? `Base ${d.base_name || d.base_id} · ${d.rel}` : 'Local (neste Órbita)'
  return (
    <section className="ob-instr-ed" data-testid={`ob-instr-${scope}`}>
      <div className="ob-line"><h4 className="ob-h ob-grow">{title}</h4>
        <span className="st-row-desc" data-testid={`ob-instr-origin-${scope}`}>{origin}{d.modified ? ` · modificado em ${fmtDate(d.modified)}` : (d.exists ? '' : ' · ainda não criado')}</span></div>
      <p className="st-row-desc">{hint}</p>
      {stale && <div className="st-msg err" role="alert" data-testid="ob-instr-stale">O arquivo mudou fora desta tela.
        <button className="ob-link" onClick={() => { setD({ ...d, sha: stale.sha, text: stale.text }); setText(stale.text || ''); setStale(null) }}>Recarregar a versão nova (descarta o que você digitou)</button></div>}
      {preview ? <div className="ob-instr-prev" data-testid="ob-instr-prev"><BrainMarkdown text={text} /></div>
        : <textarea className="txt ob-instr-ta" rows={14} value={text} maxLength={d.limit} onChange={e => setText(e.target.value)} spellCheck={false}
          placeholder="Markdown. Vale para todas as próximas mensagens deste Brain." data-testid={`ob-instr-text-${scope}`} />}
      <div className="st-row-desc">{text.length}/{d.limit} caracteres{dirty ? ' · alterações não salvas' : ''}</div>
      {msg.t && <div className={'st-msg ' + msg.k} role={msg.k === 'err' ? 'alert' : 'status'}>{msg.t}</div>}
      <div className="ob-actions">
        <button className="confirm-btn ob-primary" disabled={!dirty} onClick={save} data-testid={`ob-instr-save-${scope}`}>Salvar</button>
        <button className="confirm-btn" disabled={!dirty} onClick={() => { setText(d.text || ''); setMsg({ k: '', t: '' }) }}>Cancelar alterações</button>
        <button className="confirm-btn" onClick={() => setPreview(p => !p)} data-testid="ob-instr-toggle-prev">{preview ? 'Editar' : 'Visualizar Markdown'}</button>
        <button className="confirm-btn" onClick={() => file.current?.click()}>Importar Markdown</button>
        <input ref={file} type="file" accept=".md,.markdown,.txt,text/markdown,text/plain" hidden onChange={e => { importMd(e.target.files?.[0]); e.target.value = '' }} />
        <button className="confirm-btn" onClick={async () => setMsg(await copyText(text) ? { k: 'ok', t: 'Copiado.' } : { k: 'err', t: 'Não foi possível copiar.' })}>Copiar</button>
        {scope === 'global' && !text.trim() && <button className="confirm-btn" onClick={async () => { const r = await oGet('instr/template'); if (r.ok) setText(r.text) }} data-testid="ob-instr-template">Usar modelo de gestão de projetos</button>}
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
        <button className="confirm-btn" onClick={() => setEff(v => !v)} data-testid="ob-instr-eff-btn">{eff ? 'Voltar ao editor' : 'Visualizar instruções efetivas'}</button></div>
      <p className="st-row-desc">Nível 1 (regras de segurança e funcionamento do Órbita) é fixo e <b>não editável</b>. As instruções abaixo ajustam método e estilo; nunca enfraquecem o nível 1. Em conflito, as do projeto complementam/prevalecem sobre as globais.</p>
      {eff ? <Effective project={project} /> : <>
        <Editor project={project} scope="global" title="Nível 2 — Instruções globais" hint="Metodologia reutilizada em todos os Brains que usam esta base (arquivo BRAIN.md da base)." />
        {!isGlobal && <Editor project={project} scope="project" title="Nível 3 — Instruções deste projeto" hint="Regras particulares: arquitetura, tecnologias, convenções, ambientes, critérios de aceitação (arquivo INSTRUCOES.md do projeto na base)." />}
      </>}
    </div>
  )
}
