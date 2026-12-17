// P10.1 — conhecimento da base (projeto + global autorizado): ler, editar, importar Markdown, promover ao global.
import React, { useCallback, useEffect, useState } from 'react'
import Icon from '../Icon'
import GitPanel from './GitPanel'
import { oGet, oPost } from './obrainApi'

export default function ObrainKnowledge({ project, baseId, projectId, isGlobal }) {
  const [tree, setTree] = useState(null)
  const [doc, setDoc] = useState(null)
  const [err, setErr] = useState('')
  const [info, setInfo] = useState('')
  const [imp, setImp] = useState(null)
  const [promos, setPromos] = useState([])
  const [review, setReview] = useState(null)

  const load = useCallback(async () => {
    if (!baseId) { setTree(null); return }
    const r = await oGet('kb/tree', { base: baseId })
    if (r.ok) setTree(r); else setErr(r.error || 'Falhou.')
    const p = await oGet('promotions', { status: 'pending' }); setPromos(p.promotions || [])
  }, [baseId])
  useEffect(() => { setDoc(null); setErr(''); setInfo(''); load() }, [load, project])

  if (!baseId) return <div className="ob-pane"><div className="ob-empty" data-testid="ob-kb-none">Sem base associada. Configure em Configurações → Órbita Brain.</div></div>
  if (!tree) return <div className="ob-pane"><div className="st-row-desc">{err || 'Carregando…'}</div></div>

  const own = isGlobal ? [] : (tree.projects[projectId] || [])
  const open = async (rel) => { const r = await oGet('kb/doc', { base: baseId, rel }); if (r.ok) { setDoc({ rel, text: r.text, orig: r.text }); setErr('') } else setErr(r.error || 'Falhou.') }
  const save = async () => { const r = await oPost('kb/doc', { base: baseId, rel: doc.rel, text: doc.text }); if (r.ok) { setDoc({ ...doc, orig: doc.text }); setInfo('Salvo na base (ainda não commitado).'); setErr('') } else setErr(r.error || 'Falhou.') }
  const doImport = async () => {
    const r = await oPost('kb/import', { base: baseId, project_id: isGlobal ? '' : projectId, filename: imp.filename, text: imp.text })
    if (r.ok) { setImp(null); setInfo(`Importado em ${r.rel}`); setErr(''); load() } else setErr(r.error || 'Falhou.')
  }
  const onFile = async (e) => { const f = e.target.files?.[0]; if (!f) return; if (f.size > 256 * 1024) { setErr('Arquivo acima de 256 KB.'); return } setImp({ filename: f.name, text: await f.text() }) }
  const promote = async (rel) => {
    const r = await oPost('promotions/request', { project, base: baseId, rel })
    if (r.ok) { setInfo('Solicitação de promoção criada. Revise abaixo antes de publicar no global.'); load() } else setErr(r.error || 'Falhou.')
  }
  const approve = async () => {
    const r = await oPost('promotions/approve', { id: review.id, text: review.text, confirm: true })
    if (r.ok) { setReview(null); setInfo(`Promovido para ${r.rel}`); load() } else setErr(r.error || 'Falhou.')
  }

  const File = ({ d }) => <button className={'ob-item' + (doc?.rel === d.rel ? ' on' : '')} onClick={() => open(d.rel)} data-testid="ob-kb-file"><Icon name="note" size={12} /> <span className="ob-grow">{d.rel.split('/').slice(isGlobal ? 1 : 2).join('/') || d.rel}</span></button>

  return (
    <div className="ob-pane" data-testid="ob-knowledge">
      <h3 className="ob-h">Conhecimento · {tree.base.name}</h3>
      {err && <div className="st-msg err" role="alert">{err}</div>}
      {info && <div className="st-msg ok" role="status">{info}</div>}
      <div className="ob-split">
        <div className="ob-list">
          {!isGlobal && <><div className="st-row-label">Projeto <code>{projectId}</code></div>{own.filter(d => !d.rel.endsWith('.gitkeep')).map(d => <File key={d.rel} d={d} />)}</>}
          <div className="st-row-label">Global{!isGlobal ? ' (se autorizado)' : ''}</div>
          {tree.global.map(d => <File key={d.rel} d={d} />)}
          <div className="ob-actions">
            <label className="confirm-btn"><Icon name="upload" /> Importar .md<input type="file" accept=".md,.txt,text/markdown,text/plain" hidden onChange={onFile} data-testid="ob-import-file" /></label>
            <button className="confirm-btn" onClick={() => setImp({ filename: 'colado.md', text: '' })}>Colar texto</button>
          </div>
        </div>
        <div className="ob-detail">
          {imp && <div className="ob-form" data-testid="ob-import-form">
            <div className="st-row-label">Importar para {isGlobal ? 'o global' : <>o projeto <code>{projectId}</code></>} (tratado como dado não confiável)</div>
            <input className="txt" value={imp.filename} onChange={e => setImp({ ...imp, filename: e.target.value })} aria-label="Nome do arquivo" />
            <textarea className="txt" rows={10} value={imp.text} onChange={e => setImp({ ...imp, text: e.target.value })} data-testid="ob-import-text" />
            <div className="ob-actions"><button className="confirm-btn ob-primary" disabled={!imp.text.trim()} onClick={doImport} data-testid="ob-import-go">Importar</button><button className="confirm-btn" onClick={() => setImp(null)}>Cancelar</button></div></div>}
          {doc && !imp && <>
            <div className="ob-line"><code className="ob-grow">{doc.rel}</code>
              {!isGlobal && doc.rel.startsWith(`projects/${projectId}/`) && <button className="ob-link" onClick={() => promote(doc.rel)} data-testid="ob-promote">promover ao global…</button>}</div>
            <textarea className="txt ob-editor" rows={16} value={doc.text} onChange={e => setDoc({ ...doc, text: e.target.value })} data-testid="ob-editor" />
            <div className="ob-actions"><button className="confirm-btn ob-primary" disabled={doc.text === doc.orig} onClick={save} data-testid="ob-kb-save">Salvar</button></div></>}
          {!doc && !imp && <div className="ob-empty">Escolha um documento. Conteúdo da base é consulta — nunca concede permissões nem autoriza deploy.</div>}
        </div>
      </div>
      {promos.length > 0 && <div className="ob-proposals" data-testid="ob-promos"><b>Promoções pendentes de revisão</b>
        {promos.map(p => <div key={p.id} className="ob-prop">{p.title} <span className="st-row-desc">({p.source_rel})</span>
          <button className="ob-link" onClick={() => setReview({ id: p.id, text: p.text })}>revisar…</button>
          <button className="ob-link" onClick={async () => { await oPost('promotions/reject', { id: p.id }); load() }}>descartar</button></div>)}</div>}
      {review && <div className="ob-form" data-testid="ob-review"><div className="st-row-label">Revise e anonimize antes de publicar no conhecimento global (compartilhável com outros projetos)</div>
        <textarea className="txt" rows={10} value={review.text} onChange={e => setReview({ ...review, text: e.target.value })} />
        <div className="ob-actions"><button className="confirm-btn ob-primary" onClick={approve} data-testid="ob-promote-approve">Aprovar e publicar no global</button><button className="confirm-btn" onClick={() => setReview(null)}>Cancelar</button></div></div>}
      <details className="ob-sync"><summary>Sincronização Git desta base</summary><GitPanel baseId={baseId} /></details>
    </div>
  )
}
