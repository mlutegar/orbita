// P10.1.4 — Sincronização simplificada da base (padrão) + "Git avançado" (GitPanel) + conflitos com proposta opcional do Claude Code.
// Uma operação: verificar → buscar → resumo (elegíveis × excluídos) → commit só dos arquivos escolhidos → integrar o remoto → enviar.
import React, { useCallback, useEffect, useState } from 'react'
import Icon from '../Icon'
import GitPanel from './GitPanel'
import { oGet, oPost, fmtDate } from './obrainApi'

const STATE = {
  clean: ['ob-ok', 'Sincronizado'], dirty: ['ob-warn', 'Alterações locais'], ahead: ['ob-warn', 'Alterações para enviar'],
  behind: ['ob-warn', 'Atualizações remotas disponíveis'], diverged: ['ob-err', 'Local e remoto mudaram'],
  no_upstream: ['ob-warn', 'Ainda não publicada no GitHub'], no_remote: ['ob-muted', 'Só neste computador'], conflict: ['ob-err', 'Conflitos pendentes'],
  not_repo: ['ob-muted', 'Pasta sem Git'],
}
const ERR_HELP = {
  auth_failed: 'Falha de login no Git. Entre no GitHub neste computador (por exemplo, "gh auth login") e tente de novo.',
  permission_denied: 'Você não tem permissão de gravação neste repositório.', network: 'Sem conexão com o repositório. Suas alterações continuam salvas aqui.',
  bad_remote: 'O endereço do repositório remoto não existe ou está incorreto.', rejected: 'O remoto recebeu mudanças novas. Sincronize de novo.',
  no_identity: 'O Git não sabe quem é você. Configure user.name e user.email no Git deste computador.',
}

export default function SyncPanel({ baseId, baseName }) {
  const [p, setP] = useState(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState(null)
  const [review, setReview] = useState(null)       // { sel, message, push }
  const [remoteUrl, setRemoteUrl] = useState('')
  const [hist, setHist] = useState(null)
  const [diff, setDiff] = useState('')
  const [conf, setConf] = useState(null)           // { files, res: {path: text}, notes, assisting }

  const load = useCallback(async (fetchRemote = true) => {
    const r = await oGet('sync/plan', { base: baseId, fetch: fetchRemote ? 1 : 0 })
    setP(r)
    if (r.ok && r.state === 'conflict') {
      const c = await oGet('conflicts', { base: baseId })
      if (c.ok) setConf(cur => cur || { files: c.files, res: Object.fromEntries(c.files.map(f => [f.path, f.working])), notes: '' })
    } else setConf(null)
    return r
  }, [baseId])
  useEffect(() => { setP(null); setMsg(null); setReview(null); setConf(null); setHist(null); if (baseId) load() }, [baseId, load])
  useEffect(() => {
    const f = (e) => { const m = e.detail || {}; if (m.event === 'sync' && m.base_id === baseId && m.phase !== 'start') load(false) }
    window.addEventListener('orbita-obrain', f)
    return () => window.removeEventListener('orbita-obrain', f)
  }, [baseId, load])

  const explain = (r) => ERR_HELP[r.code] || r.error || 'Não foi possível concluir.'
  const run = async ({ files, message, push }) => {
    setBusy('sync'); setMsg(null)
    const r = await oPost('sync/run', { base: baseId, files, message, push, confirm: true }, 600000)
    setBusy('')
    if (r.code === 'conflict') { setReview(null); setConf(null); setMsg({ kind: 'err', text: 'A base mudou nos dois lados em alguns documentos. Nada foi perdido: resolva abaixo.' }); await load(false); return }
    if (!r.ok) { setMsg({ kind: 'err', text: explain(r) }); await load(false); return }
    setReview(null)
    setMsg({ kind: 'ok', text: 'Concluído: ' + (r.steps || []).map(s => `${s.step}${s.detail ? ' (' + s.detail + ')' : ''}`).join(' · ') + '.' })
    setP({ ok: true, ...r.plan, last_sync: r.synced_at })
  }
  const openReview = () => setReview({ sel: Object.fromEntries((p.eligible || []).map(e => [e.path, true])), message: p.suggested_message, push: !!p.remote_name })
  const showDiff = async (rel) => { const r = await oGet('git/diff', { base: baseId, rel }); setDiff(r.ok ? (r.diff || '(sem diferenças de texto)') : (r.error || 'Falhou.')) }
  const act = async (name, path, body, okText) => {
    setBusy(name); setMsg(null)
    const r = await oPost(path, { base: baseId, ...body }, 120000)
    setBusy('')
    setMsg(r.ok ? { kind: 'ok', text: okText } : { kind: 'err', text: explain(r) })
    await load(false)
    return r
  }
  if (!baseId) return null
  if (!p) return <div className="st-row-desc">Verificando a base…</div>
  if (p.ok === false && p.status === 403) return null
  const [cls, label] = STATE[p.state] || ['ob-muted', p.state || '']
  const chosen = review ? Object.keys(review.sel).filter(k => review.sel[k]) : []

  return (
    <div className="ob-sync" data-testid="ob-sync">
      <div className="ob-line"><b>{baseName || 'Base de conhecimento'}</b> <span className={'ob-badge ' + cls} data-testid="ob-sync-state">{label}</span></div>
      <div className="ob-stats st-row-desc">
        <span>Repositório: {p.remote_url ? <code>{p.remote_url}</code> : 'nenhum (só neste computador)'}</span>
        <span>Última sincronização: {p.last_sync ? fmtDate(p.last_sync) : '—'}</span>
        <span data-testid="ob-sync-count">Alterações locais: {p.n_changes ?? 0}</span>
        {p.behind > 0 && <span>Atualizações remotas: {p.behind}</span>}
        {p.ahead > 0 && <span>Para enviar: {p.ahead}</span>}
      </div>
      {p.fetch_error && <div className="st-msg err" role="alert" data-testid="ob-sync-fetcherr">{ERR_HELP[p.fetch_error.code] || p.fetch_error.message}</div>}

      {p.state === 'not_repo' && <div>
        <div className="st-row-desc">{p.message}</div>
        <button className="confirm-btn" disabled={!!busy} onClick={() => act('init', 'git/init', { confirm: true }, 'Repositório Git local criado.')} data-testid="ob-git-init"><Icon name="plus" /> Ativar histórico Git local</button>
      </div>}

      {p.state === 'no_remote' && <div className="ob-conf" data-testid="ob-publish">
        <b>Publicar base de conhecimento no GitHub</b>
        <div className="st-row-desc">Crie antes um repositório <b>privado</b> vazio no GitHub e cole o endereço dele. O Órbita enviará os documentos Markdown da base (nunca conversas, bancos, logs ou segredos). Nada é público por padrão.</div>
        <input className="txt" placeholder="https://github.com/empresa/brain.git" value={remoteUrl} onChange={e => setRemoteUrl(e.target.value)} data-testid="ob-remote-url" />
        <button className="confirm-btn" disabled={!!busy || !remoteUrl.trim()} data-testid="ob-remote-save"
          onClick={() => window.confirm(`Usar ${remoteUrl} como repositório desta base?`) && act('remote', 'git/remote', { url: remoteUrl, confirm: true }, 'Repositório conectado. Agora publique a base.')}>Conectar repositório</button>
      </div>}

      {p.state === 'no_upstream' && !review && <div className="st-row-desc" data-testid="ob-first-push">A base ainda não foi publicada em <code>{p.remote_url}</code> (ramo <code>{p.branch}</code>). Ao sincronizar, o Órbita faz o primeiro envio e configura o acompanhamento do ramo, sem sobrescrever nada do remoto.</div>}

      {p.state !== 'not_repo' && p.state !== 'conflict' && (
        <div className="ob-actions">
          <button className="confirm-btn ob-primary" disabled={!!busy || p.busy} onClick={openReview} data-testid="ob-sync-btn"><Icon name="refresh" /> {p.state === 'no_upstream' ? 'Publicar e sincronizar' : 'Sincronizar conhecimento'}</button>
          <button className="confirm-btn" disabled={!!busy || p.busy || !p.remote_name} onClick={() => run({ files: [], message: '', push: false })} data-testid="ob-recv"><Icon name="download" /> Receber atualizações</button>
          <button className="confirm-btn" disabled={!!busy || p.busy || !p.remote_name || (!p.ahead && !p.n_changes && p.state !== 'no_upstream')} onClick={openReview} data-testid="ob-send"><Icon name="upload" /> Enviar alterações</button>
          <button className="confirm-btn" onClick={async () => setHist((await oGet('git/history', { base: baseId })).history || [])} data-testid="ob-hist"><Icon name="clock" /> Histórico</button>
        </div>)}
      {busy === 'sync' && <div className="st-row-desc" role="status">Sincronizando… você pode continuar usando os outros projetos.</div>}

      {review && (
        <div className="ob-conf" data-testid="ob-review">
          <b>Revise antes de sincronizar</b>
          {(p.eligible || []).length === 0 && <div className="st-row-desc">Não há alterações locais para enviar; o Órbita só buscará e integrará o que veio do remoto.</div>}
          {(p.eligible || []).map(e => (
            <label key={e.path} className="ob-change"><input type="checkbox" checked={!!review.sel[e.path]} onChange={ev => setReview(r => ({ ...r, sel: { ...r.sel, [e.path]: ev.target.checked } }))} />
              <code>{e.code}</code> <span className="ob-grow">{e.path}</span>
              <button type="button" className="ob-link" onClick={ev => { ev.preventDefault(); showDiff(e.path) }}>ver alterações</button></label>))}
          {diff && <pre className="ob-diff" data-testid="ob-diff">{diff}</pre>}
          {(p.excluded || []).length > 0 && <div className="ob-excl" data-testid="ob-excluded"><b>Não serão enviados:</b>
            <ul>{p.excluded.map(x => <li key={x.path}><code>{x.path}</code> — {x.reason}</li>)}</ul></div>}
          {chosen.length > 0 && <label className="st-row-label">Mensagem do commit (sugerida, pode editar)
            <input className="txt" value={review.message} maxLength={500} onChange={e => setReview(r => ({ ...r, message: e.target.value }))} data-testid="ob-sync-msg" /></label>}
          {p.remote_name && <label className="ob-check"><input type="checkbox" checked={review.push} onChange={e => setReview(r => ({ ...r, push: e.target.checked }))} /> enviar ao GitHub (<code>{p.remote_url}</code>) depois de integrar o que veio de lá</label>}
          <div className="ob-actions">
            <button className="confirm-btn ob-primary" disabled={!!busy || (chosen.length > 0 && !review.message.trim())} data-testid="ob-sync-confirm"
              onClick={() => run({ files: chosen, message: review.message, push: review.push })}><Icon name="check" /> Confirmar sincronização</button>
            <button className="confirm-btn" onClick={() => { setReview(null); setDiff('') }}>Cancelar</button>
          </div>
        </div>)}

      {hist && <div className="ob-conf" data-testid="ob-history"><b>Histórico recente</b>
        <ul>{hist.map(h => <li key={h.sha}><code>{h.sha}</code> {h.subject} <span className="st-row-desc">— {h.author}, {h.date?.slice(0, 10)}</span></li>)}</ul>
        <button className="ob-link" onClick={() => setHist(null)}>fechar</button></div>}

      {conf && <Conflicts baseId={baseId} conf={conf} setConf={setConf} onDone={async (t) => { setMsg({ kind: 'ok', text: t }); setConf(null); await load(false) }} setMsg={setMsg} />}
      {msg && <div className={'st-msg ' + msg.kind} role="status" data-testid="ob-sync-msg-out">{msg.text}</div>}

      <details className="ob-adv"><summary>Git avançado</summary><GitPanel baseId={baseId} /></details>
    </div>
  )
}

function Conflicts({ baseId, conf, setConf, onDone, setMsg }) {
  const [busy, setBusy] = useState('')
  const assist = async () => {
    setBusy('assist'); setMsg(null)
    const r = await oPost('conflicts/assist', { base: baseId }, 300000)
    setBusy('')
    if (r.code === 'needs_human') { setMsg({ kind: 'err', text: r.message }); return }
    if (!r.ok) { setMsg({ kind: 'err', text: (r.error || 'O Claude Code não está disponível.') + ' Resolva manualmente.' }); return }
    setConf(c => ({ ...c, res: { ...c.res, ...r.proposals }, notes: r.notes, proposed: Object.keys(r.proposals) }))
    setMsg({ kind: 'ok', text: 'Proposta recebida. NADA foi aplicado: revise os textos abaixo e aplique se estiver de acordo.' + (Object.keys(r.problems || {}).length ? ' Alguns arquivos vieram inválidos e foram mantidos como estavam.' : '') })
  }
  const apply = async () => {
    if (!window.confirm('Aplicar a resolução revisada? Isso conclui a integração localmente; o envio ao GitHub continua sendo uma ação sua.')) return
    setBusy('apply'); setMsg(null)
    const r = await oPost('conflicts/apply', { base: baseId, resolutions: conf.res, confirm: true }, 120000)
    setBusy('')
    if (!r.ok) { setMsg({ kind: 'err', text: r.error || 'Não foi possível aplicar.' }); return }
    onDone(r.merged ? 'Conflitos resolvidos e integração concluída. Agora você pode sincronizar para enviar.' : 'Resolução aplicada; ainda há arquivos pendentes.')
  }
  const abort = async () => {
    if (!window.confirm('Cancelar a integração? A base volta ao estado anterior; seus commits locais ficam.')) return
    const r = await oPost('conflicts/abort', { base: baseId, confirm: true })
    if (r.ok) onDone('Integração cancelada.'); else setMsg({ kind: 'err', text: r.error || 'Falhou.' })
  }
  return (
    <div className="ob-conf" data-testid="ob-conflicts">
      <b>Conflitos: o mesmo documento mudou aqui e no GitHub</b>
      <div className="st-row-desc">As duas versões estão preservadas. Edite o texto final de cada documento (sem os marcadores &lt;&lt;&lt;&lt;&lt;&lt;&lt; ======= &gt;&gt;&gt;&gt;&gt;&gt;&gt;), ou peça uma proposta ao Claude Code — que só sugere, em sessão separada, sem ferramentas, e nunca publica.</div>
      {conf.files.map(f => (
        <div key={f.path} className="ob-conf" data-testid="ob-conflict-file">
          <code>{f.path}</code>{f.sensitive && <span className="ob-badge ob-warn"> conteúdo sensível: decida você</span>}
          <div className="ob-sides">
            <div><div className="st-row-label">Sua versão (local)</div><pre>{f.ours ?? '(removido)'}</pre><button className="ob-link" onClick={() => setConf(c => ({ ...c, res: { ...c.res, [f.path]: f.ours ?? '' } }))}>usar esta</button></div>
            <div><div className="st-row-label">Versão remota</div><pre>{f.theirs ?? '(removido)'}</pre><button className="ob-link" onClick={() => setConf(c => ({ ...c, res: { ...c.res, [f.path]: f.theirs ?? '' } }))}>usar esta</button></div>
          </div>
          <div className="st-row-label">Texto final{conf.proposed?.includes(f.path) ? ' (proposta do Claude — revise)' : ''}</div>
          <textarea className="txt" value={conf.res[f.path] ?? ''} onChange={e => setConf(c => ({ ...c, res: { ...c.res, [f.path]: e.target.value } }))} data-testid="ob-conflict-text" />
        </div>))}
      {conf.notes && <div className="st-msg" data-testid="ob-conflict-notes"><b>Notas do assistente:</b> {conf.notes}</div>}
      <div className="ob-actions">
        <button className="confirm-btn" disabled={!!busy} onClick={assist} data-testid="ob-conflict-assist"><Icon name="sparkles" /> {busy === 'assist' ? 'Pedindo proposta…' : 'Pedir proposta ao Claude Code'}</button>
        <button className="confirm-btn ob-primary" disabled={!!busy} onClick={apply} data-testid="ob-conflict-apply"><Icon name="check" /> Aplicar resolução revisada</button>
        <button className="confirm-btn" disabled={!!busy} onClick={abort} data-testid="ob-conflict-abort">Cancelar integração</button>
      </div>
    </div>
  )
}
