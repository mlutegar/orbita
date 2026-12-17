// P10.1 — estado e ações Git da base de conhecimento (fetch, pull ff-only, revisão, commit, push com confirmação).
import React, { useCallback, useEffect, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, GIT_STATE } from './obrainApi'

export function GitBadge({ baseId, onClick }) {
  const [st, setSt] = useState(null)
  useEffect(() => {
    let off = false
    if (!baseId) { setSt(null); return }
    oGet('git/status', { base: baseId }).then(r => { if (!off) setSt(r) })
    return () => { off = true }
  }, [baseId])
  if (!baseId) return <span className="ob-badge ob-muted" data-testid="ob-git-badge">sem base</span>
  if (!st) return <span className="ob-badge ob-muted" data-testid="ob-git-badge">Git…</span>
  if (!st.is_repo) return <span className="ob-badge ob-muted" data-testid="ob-git-badge" onClick={onClick}>pasta local (sem Git)</span>
  const [cls, label] = GIT_STATE[st.state] || ['ob-muted', st.state]
  return (
    <span className={'ob-badge ' + cls} data-testid="ob-git-badge" onClick={onClick} title={`${st.branch || '?'} → ${st.upstream || 'sem upstream'}`}>
      <Icon name="refresh" size={12} /> {st.branch} · {label}{st.ahead ? ` ↑${st.ahead}` : ''}{st.behind ? ` ↓${st.behind}` : ''}
    </span>
  )
}

export default function GitPanel({ baseId }) {
  const [st, setSt] = useState(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState(null)
  const [sel, setSel] = useState({})
  const [diff, setDiff] = useState('')
  const [commitMsg, setCommitMsg] = useState('')
  const [confirmPush, setConfirmPush] = useState(false)

  const load = useCallback(async () => {
    const r = await oGet('git/status', { base: baseId })
    setSt(r)
  }, [baseId])
  useEffect(() => { setSt(null); setMsg(null); setSel({}); setDiff(''); if (baseId) load() }, [baseId, load])

  const act = async (name, path, body) => {
    setBusy(name); setMsg(null)
    const r = await oPost(path, { base: baseId, ...body }, 120000)
    setBusy('')
    if (!r.ok) setMsg({ kind: 'err', text: r.error || 'Falhou.' })
    else { setMsg({ kind: 'ok', text: name === 'commit' ? `Commit ${r.sha} criado.` : name === 'push' ? 'Enviado.' : name === 'pull' ? (r.pulled ? 'Atualizado (fast-forward).' : 'Já estava atualizado.') : 'Pronto.' }); setSt(r) }
    return r
  }
  const showDiff = async (rel) => {
    const r = await oGet('git/diff', { base: baseId, rel })
    setDiff(r.ok ? (r.diff || '(sem diferenças de texto)') + (r.truncated ? '\n… (truncado)' : '') : (r.error || 'Falhou.'))
  }
  if (!baseId) return null
  if (!st) return <div className="st-row-desc">Carregando estado do Git…</div>
  if (!st.is_repo) return <div className="st-row-desc" data-testid="ob-git-norepo">
    {st.inside_other_repo ? 'A pasta está dentro de outro repositório; a sincronização Git desta base fica desativada.' : st.error === 'no_git' ? 'Git não encontrado neste computador.' : 'A pasta não é um repositório Git (somente local).'}
  </div>
  const [cls, label] = GIT_STATE[st.state] || ['ob-muted', st.state]
  const chosen = Object.keys(sel).filter(k => sel[k])
  return (
    <div className="ob-git" data-testid="ob-git">
      <div className="ob-line">
        <span className={'ob-badge ' + cls}>{label}</span>
        <span>branch <code>{st.branch || '(destacada)'}</code></span>
        <span>upstream <code>{st.upstream || '—'}</code></span>
        {st.ahead > 0 && <span>↑{st.ahead}</span>}{st.behind > 0 && <span>↓{st.behind}</span>}
      </div>
      <div className="st-row-desc">Remote: {Object.keys(st.remotes || {}).length ? Object.entries(st.remotes).map(([k, v]) => <code key={k}>{k} {v}</code>) : 'nenhum'}</div>
      <div className="ob-actions">
        <button className="confirm-btn" disabled={!!busy} onClick={() => act('fetch', 'git/fetch')} data-testid="ob-fetch"><Icon name="refresh" /> {busy === 'fetch' ? 'Buscando…' : 'Buscar (fetch)'}</button>
        <button className="confirm-btn" disabled={!!busy || !st.behind} onClick={() => act('pull', 'git/pull')} data-testid="ob-pull"><Icon name="download" /> Atualizar (somente fast-forward)</button>
        <button className="confirm-btn" disabled={!!busy} onClick={load}><Icon name="refresh" /> Reler</button>
      </div>
      {st.state === 'diverged' && <div className="st-msg err" role="alert">A base local e a remota divergiram. Resolva no Git (merge/rebase) — o Órbita não sobrescreve o trabalho de colaboradores.</div>}
      {(st.changes || []).length > 0 && (
        <div className="ob-changes" data-testid="ob-changes">
          <div className="st-row-label">Alterações locais ({st.changes.length})</div>
          {st.changes.map(c => (
            <label key={c.path} className="ob-change">
              <input type="checkbox" checked={!!sel[c.path]} onChange={e => setSel(s => ({ ...s, [c.path]: e.target.checked }))} />
              <code>{c.code}</code> <span className="ob-grow">{c.path}</span>
              <button type="button" className="ob-link" onClick={e => { e.preventDefault(); showDiff(c.path) }}>ver diferenças</button>
            </label>
          ))}
          {diff && <pre className="ob-diff" data-testid="ob-diff">{diff}</pre>}
          <input className="txt" placeholder="Mensagem do commit" value={commitMsg} maxLength={500} onChange={e => setCommitMsg(e.target.value)} data-testid="ob-commit-msg" />
          <button className="confirm-btn" disabled={!!busy || !chosen.length || !commitMsg.trim()} data-testid="ob-commit"
            onClick={async () => { const r = await act('commit', 'git/commit', { files: chosen, message: commitMsg, confirm: true }); if (r.ok) { setSel({}); setCommitMsg(''); setDiff('') } }}>
            <Icon name="check" /> Commit dos {chosen.length} selecionado(s)
          </button>
          <div className="st-row-desc">Só os arquivos marcados entram. Segredos, bancos e logs são recusados. Conversas nunca são versionadas.</div>
        </div>
      )}
      {st.ahead > 0 && !st.behind && (
        <div className="ob-actions">
          {!confirmPush
            ? <button className="confirm-btn" onClick={() => setConfirmPush(true)} data-testid="ob-push"><Icon name="upload" /> Enviar (push)…</button>
            : <><span>Enviar {st.ahead} commit(s) para <code>{st.upstream || 'remote'}</code>?</span>
              <button className="confirm-btn" disabled={!!busy} onClick={async () => { await act('push', 'git/push', { confirm: true }); setConfirmPush(false) }} data-testid="ob-push-confirm">Confirmar envio</button>
              <button className="confirm-btn" onClick={() => setConfirmPush(false)}>Cancelar</button></>}
        </div>
      )}
      {msg && <div className={'st-msg ' + msg.kind} role="status" data-testid="ob-git-msg">{msg.text}</div>}
    </div>
  )
}
