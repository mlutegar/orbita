// P10.1 — histórico de prompts numerados do Brain (P0, P1, P1.1…). P10.1.7: execução por clique + relatório de volta ao Brain.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, PROMPT_STATUS_LABEL, fmtDate } from './obrainApi'
import { obrainSet, useObrain } from './obrainStore'
import PromptCard from './PromptCard'
import ExecRunPanel from './ExecRunPanel'
import { useExecRuns, runsFor, loadRuns, putRun } from './execStore'
import OrchestrationPanel from './OrchestrationPanel'
import { WrapBatch } from './SessionWrap'
import { useLifecycles, CentralFilters, PromptRow, attentionRank } from './PromptCentral'

const STATUSES = Object.keys(PROMPT_STATUS_LABEL)
const PAGE = 50
// falha de rede/abort não pode deixar a lista presa em "Carregando": vira { ok:false } e a tela mostra o erro com "Tentar de novo"
const safeGet = (path, params) => oGet(path, params).catch(() => ({ ok: false, error: 'Sem conexão com o Órbita. Verifique a rede e tente de novo.' }))

export default function ObrainPrompts({ project }) {
  const snap = useExecRuns()
  const [editing, setEditing] = useState(null)
  const [items, setItems] = useState([])
  const [meta, setMeta] = useState({ conflicts: [], next: 'P0', total: 0, total_all: 0, cursor: null, has_more: false })
  const [phase, setPhase] = useState('loading')              // loading | ready | error
  const [moreErr, setMoreErr] = useState('')
  const [loadingMore, setLoadingMore] = useState(false)
  const [q, setQ] = useState('')
  const [dq, setDq] = useState('')                            // busca com atraso: uma requisição por pausa de digitação, nunca por tecla
  const [flt, setFlt] = useState('')
  const [lflt, setLflt] = useState('')                          // filtro por ESTADO do ciclo de vida (central)
  const [ver, setVer] = useState(0)                           // sobe a cada recarga: renova o detalhe do selecionado
  const [sel, setSel] = useState(null)
  const [form, setForm] = useState(null)
  const [err, setErr] = useState('')
  const [info, setInfo] = useState('')
  const [editing_text, setEditingText] = useState('')
  const reqRef = useRef(0)                                    // respostas atrasadas (filtro mudou) são descartadas
  const itemsRef = useRef([])
  itemsRef.current = items
  const sentinel = useRef(null)

  useEffect(() => { const t = setTimeout(() => setDq(q.trim()), 300); return () => clearTimeout(t) }, [q])
  const params = useCallback((cursor, limit) => ({ project, light: '1', limit, cursor, q: dq, status: flt }), [project, dq, flt])
  // chave estável: nada some nem duplica ao inserir/editar durante a navegação (o cursor é a chave do último item, não uma posição)
  const mergeByCode = (a, b) => { const m = new Map(a.map(p => [p.code, p])); b.forEach(p => m.set(p.code, p)); return [...m.values()] }
  // recarrega mantendo o que já estava carregado (várias páginas, se preciso), sem piscar a lista
  const load = useCallback(async ({ reset = false } = {}) => {
    const id = ++reqRef.current
    const want = reset ? 0 : itemsRef.current.length
    if (reset) { setPhase('loading'); setItems([]) }
    let acc = [], cursor = null, last = null
    for (let i = 0; i < 40; i++) {
      const r = await safeGet('prompts', params(cursor, PAGE))
      if (id !== reqRef.current) return
      if (!r.ok || !r.items) { if (acc.length === 0 && itemsRef.current.length === 0) setPhase('error'); else setMoreErr(r.error || 'Não foi possível atualizar a lista.'); return }
      last = r; acc = acc.concat(r.items); cursor = r.next_cursor
      if (!cursor || acc.length >= want) break
    }
    setItems(acc); setMoreErr('')
    setMeta(m => ({ ...m, conflicts: last.conflicts || m.conflicts, next: last.next ?? m.next, total: last.total, total_all: last.total_all, cursor, has_more: !!cursor }))
    setPhase('ready'); setVer(v => v + 1)
  }, [params])
  useEffect(() => { setSel(null); setForm(null); setEditing(null); setQ(''); setDq(''); setFlt(''); setLflt('') }, [project])
  useEffect(() => { load({ reset: true }) }, [load])
  // P10.1.41: "Ir ao prompt" da faixa de pendentes abre o prompt aqui (depois do reset por projeto) e traz o detalhe para a tela
  const { focusCode } = useObrain()
  const reveal = useRef(null)
  useEffect(() => { if (focusCode) { setSel(focusCode); reveal.current = focusCode; obrainSet({ focusCode: '' }) } }, [focusCode])
  const loadMore = useCallback(async () => {
    if (!meta.has_more || loadingMore || phase !== 'ready') return
    const id = reqRef.current
    setLoadingMore(true); setMoreErr('')
    const r = await safeGet('prompts', params(meta.cursor, PAGE))
    setLoadingMore(false)
    if (id !== reqRef.current) return
    if (!r.ok || !r.items) { setMoreErr(r.error || 'Não foi possível carregar mais prompts.'); return }
    setItems(cur => mergeByCode(cur, r.items))
    setMeta(m => ({ ...m, total: r.total, total_all: r.total_all, cursor: r.next_cursor, has_more: !!r.next_cursor }))
  }, [meta.has_more, meta.cursor, loadingMore, phase, params])
  useEffect(() => {                                           // carregamento incremental ao chegar no fim da lista
    const el = sentinel.current
    if (!el || typeof IntersectionObserver === 'undefined') return undefined
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) loadMore() }, { rootMargin: '200px' })
    io.observe(el)
    return () => io.disconnect()
  }, [loadMore, items.length])
  useEffect(() => {                                           // reconexão do SSE / aba voltou ao primeiro plano: reconcilia com o servidor
    const f = (e) => { if ((e.detail || {}).event === 'reconnected') load() }
    window.addEventListener('orbita-obrain', f)
    return () => window.removeEventListener('orbita-obrain', f)
  }, [load])
  const runs = runsFor(snap, project)
  const life = useLifecycles(items, runs)
  const counts = {}
  items.forEach(p => { const k = life[p.code].lf.key; counts[k] = (counts[k] || 0) + 1 })
  const shown = items.filter(p => !lflt || (lflt === 'attention' ? ['waiting_user', 'failed', 'report_received', 'completed'].includes(life[p.code].lf.key) : life[p.code].lf.key === lflt))
    .map((p, i) => [p, i]).sort((a, b) => (attentionRank(life[a[0].code].lf) - attentionRank(life[b[0].code].lf)) || (a[1] - b[1])).map(x => x[0])   // atenção primeiro; estável
  useEffect(() => { loadRuns(project, { force: true }) }, [project, meta.total_all])
  // a lista vem sem o corpo (leve); o corpo e as execuções do prompt selecionado chegam por consulta própria
  const [detail, setDetail] = useState(null)
  const loadDetail = useCallback(async (code) => {
    if (!code) { setDetail(null); return }
    const [pr, rr] = await Promise.all([oGet('prompts', { project, code }), oGet('prompts/runs', { project, code })])
    const p = (pr.prompts || [])[0]
    if (p) setDetail(p)
    if (rr.ok) (rr.runs || []).forEach(r => putRun(project, r))
  }, [project])
  useEffect(() => { loadDetail(sel) }, [sel, loadDetail, ver])
  // o selecionado pode não estar nas páginas carregadas (busca/filtro, criado agora): o detalhe por código basta
  const base = items.find(p => p.code === sel) || (detail && detail.code === sel ? detail : null)
  const cur = base && (detail && detail.code === sel ? { ...base, ...detail } : null)

  const detailRef = useRef(null)
  useEffect(() => { if (cur && phase === 'ready' && reveal.current === cur.code) { reveal.current = null; detailRef.current?.scrollIntoView({ block: 'nearest' }) } }, [cur, phase])

  const create = async () => {
    const r = await oPost('prompts', { project, objective: form.objective, body: form.body, parent: form.parent || undefined })
    if (!r.ok) { setErr(r.error || 'Falhou.'); return }
    setForm(null); setErr(''); setSel(r.prompt.code); load()
  }
  const update = async (fields) => {
    const r = await oPost('prompts/update', { project, code: cur.code, rev: cur.rev, ...fields })
    if (!r.ok) setErr(r.error || 'Falhou.'); else { setErr(''); load() }
  }
  const publish = async (overwrite) => {
    const r = await oPost('prompts/publish', { project, code: cur.code, overwrite })
    if (r.ok) setInfo(`Publicado em ${r.rel}`)
    else { setInfo(''); setErr(r.error || 'Falhou.') }
    load()
  }

  return (
    <div className="ob-pane ob-prompts" data-testid="ob-prompts">
      <div className="ob-line"><h3 className="ob-h ob-grow">Prompts</h3>
        <button className="confirm-btn" onClick={() => setForm({ objective: '', body: '', parent: '' })} data-testid="ob-new-prompt"><Icon name="plus" /> Novo (próximo: {meta.next})</button></div>
      {meta.conflicts.length > 0 && <div className="st-msg err" role="alert" data-testid="ob-prompt-conflicts">
        Conflito de numeração com a base (outro colaborador/janela): {meta.conflicts.map(c => `${c.code} (${c.kind === 'remote_only' ? 'só na base' : 'diverge'})`).join(', ')}. Novos códigos já pulam os ocupados; revise antes de publicar.</div>}
      {err && <div className="st-msg err" role="alert">{err}</div>}
      {info && <div className="st-msg ok" role="status">{info}</div>}
      {form && <div className="ob-form">
        <input className="txt" placeholder="Objetivo" value={form.objective} onChange={e => setForm({ ...form, objective: e.target.value })} data-testid="ob-p-obj" />
        <input className="txt" placeholder="Subprompt de… (ex.: P1 → P1.1; vazio = próximo nível 0)" value={form.parent} onChange={e => setForm({ ...form, parent: e.target.value.toUpperCase() })} />
        <textarea className="txt" rows={8} placeholder="Prompt completo" value={form.body} onChange={e => setForm({ ...form, body: e.target.value })} data-testid="ob-p-body" />
        <div className="ob-actions"><button className="confirm-btn ob-primary" disabled={!form.objective.trim() || !form.body.trim()} onClick={create} data-testid="ob-p-create">Criar</button>
          <button className="confirm-btn" onClick={() => setForm(null)}>Cancelar</button></div></div>}
      <div className="ob-split">
        <div className="ob-listcol">
          <div className="ob-filter" role="search">
            <input className="txt" type="search" placeholder="Buscar prompts (código, objetivo, texto)" value={q} onChange={e => setQ(e.target.value)} aria-label="Buscar prompts" data-testid="ob-p-search" />
            <select className="txt" value={flt} onChange={e => setFlt(e.target.value)} aria-label="Filtrar por status" data-testid="ob-p-filter">
              <option value="">Todos os status</option>{STATUSES.map(s => <option key={s} value={s}>{PROMPT_STATUS_LABEL[s]}</option>)}</select>
          </div>
          <WrapBatch project={project} />
          <OrchestrationPanel project={project} onChanged={() => loadRuns(project, { force: true })} />
          {phase === 'ready' && items.length > 0 && <CentralFilters counts={counts} value={lflt} onChange={setLflt} />}
          {phase === 'ready' && <div className="ob-count st-row-desc" role="status" data-testid="ob-p-count">
            {meta.total === meta.total_all ? `${items.length} de ${meta.total} prompts` : `${items.length} de ${meta.total} encontrados (${meta.total_all} no projeto)`}</div>}
          <div className="ob-list" role="list" aria-busy={phase === 'loading'}>
            {phase === 'loading' && <div className="ob-empty" data-testid="ob-p-loading">Carregando prompts…</div>}
            {phase === 'error' && <div className="st-msg err" role="alert" data-testid="ob-p-error">Não foi possível carregar os prompts.
              <div className="ob-actions"><button className="confirm-btn" onClick={() => load({ reset: true })} data-testid="ob-p-retry">Tentar de novo</button></div></div>}
            {phase === 'ready' && items.length === 0 && <div className="ob-empty" data-testid="ob-p-empty">
              {meta.total_all > 0 ? 'Nenhum prompt corresponde à busca ou ao filtro.' : 'Nenhum prompt. O Brain pode propor blocos que você salva aqui.'}</div>}
            {shown.map(p => <PromptRow key={p.code} project={project} p={p} info={life[p.code]} selected={sel === p.code} onSelect={() => { setSel(p.code); setErr(''); setInfo('') }} />)}
            {phase === 'ready' && items.length > 0 && shown.length === 0 && <div className="ob-empty" data-testid="ob-p-life-empty">Nenhum prompt carregado neste estado.</div>}
            {phase === 'ready' && meta.has_more && <div ref={sentinel} className="ob-more" data-testid="ob-p-more">
              <button className="confirm-btn" onClick={loadMore} disabled={loadingMore} data-testid="ob-p-load-more">{loadingMore ? 'Carregando…' : 'Carregar mais'}</button></div>}
            {moreErr && <div className="st-msg err" role="alert" data-testid="ob-p-more-err">{moreErr}</div>}
          </div>
        </div>
        {cur && <div className="ob-detail" ref={detailRef} data-testid="ob-prompt-detail" key={cur.code}>
          <div className="ob-line"><h4 className="ob-h ob-grow">{cur.code} — {cur.objective}</h4><span className="st-row-desc">{fmtDate(cur.created_at)} · rev {cur.rev}</span></div>
          {editing === cur.code
            ? <div className="ob-form"><textarea className="txt ob-exec-ta" rows={14} value={editing_text} onChange={e => setEditingText(e.target.value)} data-testid="ob-p-edit-text" />
              <div className="ob-actions"><button className="confirm-btn ob-primary" onClick={async () => { await update({ body: editing_text }); setEditing(null) }} data-testid="ob-p-edit-save">Salvar</button>
                <button className="confirm-btn" onClick={() => setEditing(null)}>Cancelar</button></div></div>
            : <PromptCard project={project} code={cur.code} title={cur.objective} text={cur.body} status={cur.status} sourceMsg={cur.source_msg}
              runs={runs.filter(r => r.code === cur.code)} onChanged={() => { load(); loadRuns(project, { force: true }) }}
              onEdit={() => { setEditingText(cur.body); setEditing(cur.code) }} canExecute={project !== 'global'} />}
          {runs.filter(r => r.code === cur.code).length > 0 && <div className="ob-runs" data-testid="ob-runs"><b>Execuções</b>
            {runs.filter(r => r.code === cur.code).map(r => <div key={r.id} data-testid="ob-run"><ExecRunPanel run={r} project={project} compact /></div>)}</div>}
          <div className="ob-actions">
            <select className="txt" value={cur.status} onChange={e => update({ status: e.target.value })} aria-label="Status">{STATUSES.map(s => <option key={s} value={s}>{PROMPT_STATUS_LABEL[s]}</option>)}</select>
            <button className="confirm-btn" onClick={() => publish(false)}><Icon name="upload" /> Publicar na base</button>
          </div>
          {['dependencies', 'decisions', 'report', 'commits', 'pending'].map(f => (
            <label key={f + cur.rev} className="ob-field"><span className="st-row-label">{{ dependencies: 'Dependências', decisions: 'Decisões', report: 'Relatório', commits: 'Commits relacionados', pending: 'Pendências' }[f]}</span>
              <textarea className="txt" rows={f === 'report' ? 4 : 2} defaultValue={cur[f] || ''} onBlur={e => { if (e.target.value !== (cur[f] || '')) update({ [f]: e.target.value }) }} /></label>))}
          <div className="st-row-desc">&ldquo;Executar no Claude Code&rdquo; abre uma aba nomeada {cur.code} neste projeto e envia o texto completo. A orquestração autônoma de vários agentes é o P10.3.</div>
        </div>}
      </div>
    </div>
  )
}
