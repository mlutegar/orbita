// P10.1.15.2 — Central de Evidências do Brain: prints do projeto (importados ou registrados por agente autorizado), com a autorização de captura
// (desligada por padrão, por escopo, revogável). Autorizar NÃO é capturar. Imagens são dados não confiáveis (nunca executadas).
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { T } from '../../api'
import { oGet, oPost, copyText, fmtDate } from './obrainApi'

const fileUrl = (project, id, o = {}) => `/api/obrain/evidence/file?project=${encodeURIComponent(project)}&id=${encodeURIComponent(id)}${o.thumb ? '&thumb=1' : ''}${o.inline ? '&inline=1' : ''}&t=${encodeURIComponent(T)}`
const SCOPE = { project: 'Projeto inteiro', prompt: 'Um prompt', run: 'Uma execução' }
const fmtSize = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round((n || 0) / 1024))} KB`)

function upload(project, file, q) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest()
    const qs = Object.entries({ project, name: file.name || 'print.png', ...q }).filter(([, v]) => v !== '' && v !== undefined)
      .map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&')
    xhr.open('POST', `/api/obrain/evidence/import?${qs}&t=${encodeURIComponent(T)}`)
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.onload = () => { let d = {}; try { d = JSON.parse(xhr.responseText) } catch { /* não-JSON */ } resolve(xhr.status === 200 && d.ok ? { ok: true, item: d.item } : { ok: false, error: d.error || `Falha no envio (HTTP ${xhr.status}).` }) }
    xhr.onerror = () => resolve({ ok: false, error: 'Conexão interrompida durante o envio.' })
    xhr.timeout = 120000; xhr.ontimeout = () => resolve({ ok: false, error: 'O envio demorou demais.' })
    xhr.send(file)
  })
}

function Viewer({ project, it, onClose, onChanged }) {
  const [desc, setDesc] = useState(it.description || '')
  const [msg, setMsg] = useState('')
  const save = async () => { const r = await oPost('evidence/update', { project, id: it.id, description: desc }); setMsg(r.ok ? 'Descrição salva.' : (r.error || 'Falhou.')); if (r.ok) onChanged() }
  return (
    <div className="ob-modal" role="dialog" aria-modal="true" aria-label={`Evidência ${it.name}`} data-testid="ob-ev-viewer" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="ob-modalbox ob-viewer">
        <div className="ob-actions"><b className="ob-attname">{it.name}</b><span className="ob-grow" /><button className="ob-link" onClick={onClose} aria-label="Fechar"><Icon name="x" size={14} /> fechar</button></div>
        <div className="ob-imgwrap"><img className="ob-evfull" alt={it.description || it.name} src={fileUrl(project, it.id, { inline: true })} /></div>
        <label className="st-row-label" htmlFor="ob-ev-desc">Descrição</label>
        <textarea id="ob-ev-desc" className="txt" rows={2} maxLength={500} value={desc} onChange={e => setDesc(e.target.value)} data-testid="ob-ev-desc" />
        <dl className="ob-attmeta">
          <dt>Origem</dt><dd>{it.source === 'agent' ? 'registrada por agente autorizado' : 'importada por você'}</dd>
          <dt>Data</dt><dd>{fmtDate(it.created_at)}</dd><dt>Prompt</dt><dd>{it.prompt_code || '—'}</dd><dt>Execução</dt><dd>{it.run_id || '—'}</dd>
          <dt>Autorização</dt><dd>{it.auth_state}</dd><dt>Dados</dt><dd>{it.synthetic ? 'declarados sintéticos' : 'NÃO declarados como sintéticos'}</dd>
          <dt>Imagem</dt><dd>{it.width}×{it.height} · {fmtSize(it.bytes)}</dd><dt>Armazenamento</dt><dd><code>{it.path}</code> (privado)</dd>
        </dl>
        <div className="ob-actions">
          <button className="confirm-btn" onClick={save} data-testid="ob-ev-save"><Icon name="check" /> Salvar descrição</button>
          <a className="confirm-btn" href={fileUrl(project, it.id)} download={it.name} data-testid="ob-ev-download"><Icon name="download" /> Baixar</a>
        </div>
        {msg && <div className="st-msg" role="status">{msg}</div>}
      </div>
    </div>
  )
}

function GrantForm({ project, onDone }) {
  const [scope, setScope] = useState('project')
  const [prompts, setPrompts] = useState([])
  const [runs, setRuns] = useState([])
  const [code, setCode] = useState('')
  const [run, setRun] = useState('')
  const [label, setLabel] = useState('')
  const [err, setErr] = useState('')
  useEffect(() => { oGet('prompts', { project }).then(r => setPrompts(r.prompts || [])) }, [project])
  useEffect(() => { if (scope === 'run' && code) oGet('prompts/runs', { project, code }).then(r => setRuns(r.runs || [])); else setRuns([]) }, [scope, code, project])
  const ok = scope === 'project' || (scope === 'prompt' && code) || (scope === 'run' && code && run)
  const go = async () => {
    setErr('')
    const r = await oPost('evidence/grant', { project, scope, prompt_code: scope === 'project' ? '' : code, run_id: scope === 'run' ? run : '', label })
    if (!r.ok) setErr(r.error || 'Não foi possível autorizar.'); else onDone(r)
  }
  return (
    <div className="ob-evform" data-testid="ob-ev-grantform">
      <div className="st-row-desc">Escolha onde os agentes podem registrar prints sintéticos. Você pode revogar a qualquer momento.</div>
      <label className="st-row-label" htmlFor="ob-ev-scope">Escopo</label>
      <select id="ob-ev-scope" className="txt" value={scope} onChange={e => setScope(e.target.value)} data-testid="ob-ev-scope">{Object.entries(SCOPE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
      {scope !== 'project' && <><label className="st-row-label" htmlFor="ob-ev-prompt">Prompt</label>
        <select id="ob-ev-prompt" className="txt" value={code} onChange={e => { setCode(e.target.value); setRun('') }} data-testid="ob-ev-prompt"><option value="">Selecione…</option>{prompts.map(p => <option key={p.code} value={p.code}>{p.code} — {(p.title || p.objective || '').slice(0, 60)}</option>)}</select></>}
      {scope === 'run' && <><label className="st-row-label" htmlFor="ob-ev-run">Execução</label>
        <select id="ob-ev-run" className="txt" value={run} onChange={e => setRun(e.target.value)} data-testid="ob-ev-run"><option value="">Selecione…</option>{runs.map(r => <option key={r.id} value={r.id}>{r.code} · tentativa {r.attempt} · {fmtDate(r.created_at)}</option>)}</select></>}
      <input className="txt" placeholder="Rótulo (opcional)" maxLength={80} value={label} onChange={e => setLabel(e.target.value)} />
      {err && <div className="st-msg err" role="alert">{err}</div>}
      <div className="ob-actions"><button className="confirm-btn" disabled={!ok} onClick={go} data-testid="ob-ev-grant-go"><Icon name="check" /> Permitir prints neste escopo</button></div>
    </div>
  )
}

export default function ObrainEvidencias({ project }) {
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const [form, setForm] = useState(false)
  const [fresh, setFresh] = useState(null)      // {token, instructions}: exibido UMA vez
  const [view, setView] = useState(null)
  const [busy, setBusy] = useState(false)
  const [impDesc, setImpDesc] = useState('')
  const [synthetic, setSynthetic] = useState(true)
  const [brain, setBrain] = useState(false)
  const fileRef = useRef(null)

  const load = useCallback(async () => { const r = await oGet('evidence', { project }); if (r.ok) setD(r); else setErr(r.error || 'Não foi possível carregar as evidências.') }, [project])
  useEffect(() => { load() }, [load])
  const call = async (path, body, okMsg) => { setErr(''); const r = await oPost(path, { project, ...body }); if (!r.ok) setErr(r.error || 'Falhou.'); else { if (okMsg) setMsg(okMsg); await load() } return r }

  const doImport = async (file) => {
    if (!file) return
    setBusy(true); setErr(''); setMsg('')
    const r = await upload(project, file, { desc: impDesc, synthetic: synthetic ? '1' : '0', brain: brain ? '1' : '0' })
    setBusy(false)
    if (fileRef.current) fileRef.current.value = ''
    if (!r.ok) { setErr(r.error); return }
    setImpDesc(''); setMsg(`Evidência ${r.item.name} importada.`); load()
  }

  if (!d) return <div className="ob-pane" data-testid="ob-evidencias">{err ? <div className="st-msg err" role="alert">{err}</div> : <div className="ob-empty">Carregando…</div>}</div>
  const active = d.grants.filter(g => g.state === 'ativa')
  const pref = d.prefs?.prints
  return (
    <div className="ob-pane" data-testid="ob-evidencias">
      <h3 className="ob-h">Evidências</h3>
      <div className="st-row-desc">Prints do projeto, guardados em armazenamento privado do Órbita (fora da base e do Git). O Brain só consulta os <b>metadados</b> das que você liberar; ele não vê a imagem.</div>
      {err && <div className="st-msg err" role="alert">{err}</div>}
      {msg && <div className="st-msg" role="status">{msg}</div>}

      <section className="ob-evcard" aria-label="Autorização de prints por agentes" data-testid="ob-ev-auth">
        <div className="ob-actions"><b>Prints por agentes</b>
          <span className={`ob-badge ${active.length ? 'ob-warn' : 'ob-muted'}`} data-testid="ob-ev-state">{active.length ? `${active.length} autorização(ões) ativa(s)` : 'Desligado'}</span>
          <span className="ob-grow" />
          {!form && <button className="confirm-btn" onClick={() => { setForm(true); setFresh(null) }} data-testid="ob-ev-allow"><Icon name="plus" /> Permitir prints por agentes</button>}
        </div>
        <div className="st-row-desc">Desligado por padrão. Autorizar não captura nada: o agente só pode registrar prints sintéticos da própria tarefa, dentro do escopo escolhido. Sem captura da tela pessoal nem contínua.</div>
        {form && <GrantForm project={project} onDone={(r) => { setForm(false); setFresh(r); load() }} />}
        {fresh && (
          <div className="ob-evfresh" data-testid="ob-ev-fresh">
            <div className="st-msg">Autorização criada. Copie a instrução abaixo para o agente: <b>o token não será mostrado de novo</b>.</div>
            <textarea className="txt" readOnly rows={5} value={fresh.instructions} data-testid="ob-ev-instr" />
            <div className="ob-actions"><button className="confirm-btn" onClick={async () => setMsg((await copyText(fresh.instructions)) ? 'Instrução copiada.' : 'Não foi possível copiar.')}><Icon name="copy" /> Copiar instrução</button>
              <button className="confirm-btn" onClick={() => setFresh(null)}>Já copiei</button></div>
          </div>)}
        {d.grants.length > 0 && (
          <ul className="ob-evgrants">{d.grants.map(g => (
            <li key={g.id} data-testid="ob-ev-grant"><span className={`ob-badge ${g.state === 'ativa' ? 'ob-warn' : 'ob-muted'}`}>{g.state}</span> {SCOPE[g.scope]}{g.prompt_code ? ` · ${g.prompt_code}` : ''}{g.run_id ? ' · execução' : ''}{g.label ? ` · ${g.label}` : ''} · {g.uses || 0} registro(s) · {fmtDate(g.created_at)}
              {g.state === 'ativa' && <> <button className="ob-link" onClick={() => { if (window.confirm('Revogar? O agente perde o acesso agora; as imagens já registradas continuam, mas o Brain deixa de consultá-las.')) call('evidence/revoke', { id: g.id }, 'Autorização revogada.') }} data-testid="ob-ev-revoke">revogar</button>
                <button className="ob-link" onClick={() => { if (window.confirm('Revogar E APAGAR as imagens registradas por esta autorização?')) call('evidence/revoke', { id: g.id, purge: true }, 'Autorização revogada e imagens apagadas.') }}>revogar e apagar imagens</button></>}
            </li>))}</ul>)}
      </section>

      <section className="ob-evcard" aria-label="Prints em entregas para cliente">
        <b>Prints em entregas visuais para cliente</b>
        <div className="st-row-desc">O Brain pergunta uma vez (modo COMPLETO). Sua decisão fica aqui e ele a respeita.</div>
        <div className="ob-actions" role="group" aria-label="Decisão sobre prints">
          {[[null, 'Perguntar (padrão)'], ['yes', 'Quero, com dados sintéticos'], ['no', 'Não quero']].map(([v, l]) => (
            <button key={String(v)} className={`confirm-btn${pref === v || (v === null && !pref) ? ' on' : ''}`} aria-pressed={(pref || null) === v} onClick={() => call('evidence/pref', { value: v })} data-testid={`ob-ev-pref-${v || 'ask'}`}>{l}</button>))}
        </div>
      </section>

      <section className="ob-evcard" aria-label="Importar evidência">
        <b>Importar print</b>
        <div className="st-row-desc">PNG, JPEG, WebP ou GIF, até {Math.round(d.limits.max_bytes / 1048576)} MB. Use só dados sintéticos; não inclua senhas nem dados reais.</div>
        <input className="txt" placeholder="Descrição (opcional)" maxLength={500} value={impDesc} onChange={e => setImpDesc(e.target.value)} data-testid="ob-ev-impdesc" />
        <label className="ob-evchk"><input type="checkbox" checked={synthetic} onChange={e => setSynthetic(e.target.checked)} /> Dados sintéticos</label>
        <label className="ob-evchk"><input type="checkbox" checked={brain} onChange={e => setBrain(e.target.checked)} /> Liberar metadados ao Brain</label>
        <div className="ob-actions"><input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={e => doImport(e.target.files?.[0])} disabled={busy} data-testid="ob-ev-file" aria-label="Escolher imagem" />{busy && <span className="ob-muted">Enviando…</span>}</div>
      </section>

      <div className="st-row-label">{d.items.length} evidência(s) · {fmtSize(d.usage.bytes)}</div>
      {d.items.length === 0 && <div className="ob-empty">Nenhuma evidência ainda.</div>}
      <div className="ob-evgrid">
        {d.items.map(it => (
          <article key={it.id} className="ob-evitem" data-testid="ob-ev-item">
            <button className="ob-evthumb" onClick={() => setView(it)} aria-label={`Ver ${it.name}`}><img alt="" loading="lazy" src={fileUrl(project, it.id, { thumb: true })} /></button>
            <div className="ob-evmeta">
              <b className="ob-attname" title={it.name}>{it.name}</b>
              <div className="st-row-desc">{it.description || 'sem descrição'}</div>
              <div className="ob-meta">{it.source === 'agent' ? 'agente' : 'importada'} · {fmtDate(it.created_at)}{it.prompt_code ? ` · ${it.prompt_code}` : ''}{it.run_id ? ' · execução' : ''}</div>
              <div className="ob-actions">
                <span className={`ob-badge ${it.auth_state === 'revogada' ? 'ob-err' : 'ob-muted'}`}>{it.auth_state === 'manual' ? 'importada' : `autorização ${it.auth_state}`}</span>
                {!it.synthetic && <span className="ob-badge ob-warn">dados não sintéticos</span>}
              </div>
              <label className="ob-evchk"><input type="checkbox" checked={!!it.brain_access} onChange={e => call('evidence/update', { id: it.id, brain_access: e.target.checked })} data-testid="ob-ev-brain" /> Brain consulta metadados</label>
              <div className="ob-actions">
                <button className="ob-link" onClick={() => setView(it)}>ver</button>
                <a className="ob-link" href={fileUrl(project, it.id)} download={it.name}><Icon name="download" size={12} /> baixar</a>
                <button className="ob-link" onClick={() => { if (window.confirm('Excluir esta evidência e a imagem?')) call('evidence/delete', { id: it.id }, 'Evidência excluída.') }} data-testid="ob-ev-del"><Icon name="trash" size={12} /> excluir</button>
              </div>
            </div>
          </article>))}
      </div>
      <div className="st-row-desc">{d.storage}</div>
      {view && <Viewer project={project} it={view} onClose={() => setView(null)} onChanged={load} />}
    </div>
  )
}
