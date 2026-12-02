import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../api'
import { copyToClipboard } from '../utils/clipboard'
import Icon from './Icon'

/** Settings → "Diagnóstico": Claude Code (caminho, versão, login), pastas, porta, Tailscale. */
export default function DiagnosticsPanel() {
  const [cli, setCli] = useState(null)
  const [diag, setDiag] = useState(null)
  const [path, setPath] = useState('')
  const [msg, setMsg] = useState(null)       // { ok, text }
  const [busy, setBusy] = useState('')
  const [copied, setCopied] = useState(false)

  const loadCli = useCallback(async () => {
    try {
      const r = await apiFetch('/api/claude/cli')
      if (r.ok) { const d = await r.json(); setCli(d); setPath(p => p || d.configured || '') }
    } catch { /* ignora */ }
  }, [])
  const loadDiag = useCallback(async () => {
    setBusy('diag')
    try {
      const r = await apiFetch('/api/diagnostics', { timeout: 40000 })
      if (r.ok) setDiag(await r.json())
    } catch { setMsg({ ok: false, text: 'Não foi possível montar o diagnóstico.' }) }
    setBusy('')
  }, [])
  useEffect(() => { loadCli(); loadDiag() }, [loadCli, loadDiag])

  async function call(name, url, body) {
    setBusy(name); setMsg(null)
    try {
      const r = await api(url, body || {}, { noRetry: true, timeout: 45000 })
      const d = await r.json().catch(() => ({}))
      setBusy('')
      return { ok: r.ok && d.ok !== false, d }
    } catch { setBusy(''); return { ok: false, d: { error: 'Sem resposta do Órbita.' } } }
  }
  async function detect() {
    const { ok, d } = await call('detect', '/api/claude/cli/detect')
    if (ok) { setPath(d.path); setMsg({ ok: true, text: `Encontrado: ${d.path} (${d.source})` }) }
    else setMsg({ ok: false, text: `${d.error || 'Não encontrado.'} ${d.next_step || ''}` })
    loadCli(); loadDiag()
  }
  async function test() {
    const { ok, d } = await call('test', '/api/claude/cli/test', { path: path.trim() })
    setMsg(ok ? { ok: true, text: `Funciona: Claude Code ${d.version} (${d.path})` }
      : { ok: false, text: `Falhou: ${d.error || 'erro'} ${d.next_step || ''}` })
  }
  async function save() {
    const { ok, d } = await call('save', '/api/claude/cli/set', { path: path.trim() })
    setMsg(ok ? { ok: true, text: path.trim() ? 'Caminho salvo.' : 'Voltou ao modo automático.' } : { ok: false, text: d.error || 'Não foi possível salvar.' })
    loadCli(); loadDiag()
  }
  async function copy() {
    await copyToClipboard(diag?.report || '')
    setCopied(true); setTimeout(() => setCopied(false), 1800)
  }

  const c = diag?.claude
  const eff = cli?.effective
  const card = { background: 'var(--card)', padding: '16px', borderRadius: '12px' }
  const row = { fontSize: 13, margin: '2px 0' }
  return (
    <div style={card} id="diagnostics">
      <h3 style={{ margin: '0 0 6px 0' }}>Diagnóstico</h3>

      <div style={{ fontSize: 13, marginBottom: 4 }}><b>Caminho do Claude Code</b></div>
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
        <input className="txt" style={{ flex: 1, minWidth: 180, padding: 8, fontSize: 13 }}
               placeholder={eff ? eff.path : 'automático (não encontrado)'}
               value={path} onChange={e => setPath(e.target.value)} />
        <button className="confirm-btn" disabled={!!busy} onClick={detect}>{busy === 'detect' ? 'Procurando…' : 'Detectar'}</button>
        <button className="confirm-btn" disabled={!!busy} onClick={test}>{busy === 'test' ? 'Testando…' : 'Testar'}</button>
        <button className="confirm-btn" disabled={!!busy} onClick={save}>Salvar</button>
      </div>
      <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 4 }}>
        Deixe em branco para o Órbita procurar sozinho. No Windows use o claude.exe (não o claude.cmd do npm).
        “Detectar”, “Testar” (roda claude --version) e “Salvar” só funcionam no próprio computador.
      </div>
      {msg && <div style={{ fontSize: 13, marginTop: 8, color: msg.ok ? '#4ade80' : '#f87171', wordBreak: 'break-all' }}>{msg.text}</div>}

      <div style={{ marginTop: 14 }}>
        {!diag && <div style={row}>Coletando…</div>}
        {diag && (
          <>
            <div style={row}>Órbita <b>{diag.app_version}</b> · porta {diag.port} · {diag.frozen ? 'instalado' : 'modo código'}</div>
            <div style={row}>Claude Code: <b>{c.path || 'NÃO ENCONTRADO'}</b>{c.source ? ` (${c.source})` : ''}</div>
            <div style={row}>Versão: {c.version || '—'}{c.version_error ? ` · ${c.version_error}` : ''}</div>
            <div style={row}>Login: {c.logged_in === true ? <><Icon name="done" />{" ok"}</> : c.logged_in === false ? <><Icon name="error" />{" NÃO logado"}</> : 'não verificado'}{c.auth_method ? ` (${c.auth_method})` : ''}</div>
            <div style={row}>Tailscale: {diag.tailscale_ip || 'não detectado'}</div>
            <div style={{ ...row, marginTop: 6 }}>Pastas permitidas:</div>
            {diag.allowed_roots.map(r => <div key={r} style={{ ...row, fontFamily: 'monospace', fontSize: 12, wordBreak: 'break-all' }}>• {r}</div>)}
          </>
        )}
      </div>
      <div style={{ marginTop: 12, display: 'flex', gap: 8 }}>
        <button className="confirm-btn" disabled={!diag} onClick={copy}>{copied ? <>{"Copiado "}<Icon name="check" /></> : 'Copiar diagnóstico'}</button>
        <button className="confirm-btn" disabled={busy === 'diag'} onClick={loadDiag}>{busy === 'diag' ? 'Atualizando…' : <><Icon name="refresh" />{" Atualizar"}</>}</button>
      </div>
    </div>
  )
}
